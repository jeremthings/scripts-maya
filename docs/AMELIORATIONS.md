# Journal des améliorations

Tenu **à chaque itération** (chaque commit de fond ou chaque version). Son but :
voir ce qui s'améliore et **prévenir les problèmes avant qu'ils arrivent en production**.

Il complète les autres fichiers sans les répéter :

| Fichier | Rôle |
|---|---|
| `CHANGELOG.md` | **Quoi** : liste officielle par version |
| `JOURNAL.md` | **Pourquoi** : décisions, contexte, ce qui a été testé |
| `docs/AMELIORATIONS.md` (ce fichier) | **Qualité** : améliorations par domaine, risques, backlog |

## Les 5 domaines

| Code | Domaine | Ce qu'on y suit |
|---|---|---|
| **UI** | UI / UX | Fenêtres, lisibilité, clics, retours à l'artiste, accessibilité, petits écrans |
| **OUT** | Outils | Comportement des outils côté artiste : résultats, cas limites, sécurité de la scène |
| **CODE** | Scripts / code | Architecture, dette technique, compatibilité Maya / Python, performance, tests |
| **INST** | Installation & pipeline | Installation, mises à jour, versions, GitHub, ferme de rendu |
| **DOC** | Documentation | Fiches outils, journal, conventions, clarté |

## Légende

- **Statut** : ✅ fait · 🔧 en cours · 📋 prévu · 🧪 à tester dans Maya
- **Risque** : 🔴 peut casser ou abîmer une scène · 🟠 gêne ou résultat faux · 🟢 confort
- **Priorité backlog** : P1 prochaine itération · P2 bientôt · P3 un jour

---

## Itération 0.38.2 - 2026-12-09 : asset multi-shaders, vitres sautées, Remplacer

Retour de Jérémie (capture) : « 0 couche ajoutée sur 0 shader, Sauté : ConcreteBase_MAT : déjà 7 couches » sur un
asset à plusieurs shaders sur un seul mesh ; « ça doit juste éviter ce qui s'appelle glass, window ». Et « tout est
noir dans ma scène » (viewport : les nœuds Arnold, aiNoise / aiLayerRgba, ne s'y affichent pas ; l'IPR fait foi).

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Vitres sautées par défaut (nom ou transmission >= 0.5), cadre de fenêtre gardé ; option ⋯ pour les inclure | ✅ 🧪 |
| OUT | Shader déjà grungé : Remplacer / Ajouter par-dessus / Annuler (avant : empilement jusqu'à 7 puis refus) | ✅ 🧪 |
| OUT | Recette qui ne tient pas : shader sauté entier avec la raison (avant : posée à moitié) | ✅ 🧪 |
| CODE | Tests : noms de vitres (8 cas dont WindowFrame, namespace), transmission, recette sans la place, Remplacer | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟢 | Un shader nommé « window » qui n'est pas une vitre (volet) sauté à tort | Message « Vitres sautées : ... » visible ; option ⋯ |
| UI | 🟠 | Viewport noir sur les assets grungés : l'artiste croit que c'est cassé | Bouton « Voir en IPR » ; à étudier : couleur viewport de secours (backlog) |

### Idées de micro-gains
- Couleur viewport de secours : copier l'original dans la couleur hardware du shader pour que le viewport ne
  soit pas noir.

## Itération 0.38.1 - 2026-12-09 : murs enduits dans Exemples

Demande : « ajoute les murs enduits dans Exemples ».

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Entrée Exemples « Grunge : murs de briques enduits » (mode « mur » du banc, comme les autres bancs) | ✅ 🧪 |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟢 | Aucun nouveau : même constructeur que les autres bancs (question Sauver avant, textures générées dans le dossier utilisateur) | check.py ouvre chaque exemple à constructeur sur la fausse scène |

### Idées de micro-gains
- Exemples : un filtre « Grunge » (6 entrées maintenant).

## Itération 0.38.0 - 2026-12-09 : displacement, bump et normale qui coïncident ; weathering

Demandes : « le plus important c'est le mix de displacement et de bump avec la normale, que tout ça coïncide super
bien ; je veux les tests dans les exemples de tous les types de shader » ; « un exemple weathering, avec des masques
basés sur la normale, rendre dusty et weathered un asset, customizable avec des paramètres bien choisis ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Pile displacement (aiLayerFloat) insérée avant le displacementShader du SG, emplacements alignés sur la couleur ; niveau de l'Enduit (0.95) avec le même masque ; retour exact | ✅ 🧪 |
| OUT | Couches « couvre » (Enduit, Mousse) : blendColors normale d'origine -> normale lisse (aiStateVector Ns partagé) sous le masque, puis le relief de la couche | ✅ 🧪 |
| OUT | Chaîne de normales reconstruite dans l'ordre des emplacements à chaque ajout / retrait / ▲ ▼ ; ne touche jamais un bump posé au-dessus par un autre outil | ✅ 🧪 |
| OUT | Carte de hauteur en projection auto = place2d de la texture de l'artiste (mêmes UV, même répétition) ; grunge map et texture restent en triplanaire (Taille des taches) | ✅ 🧪 |
| OUT | Réglage Pente pour les dépôts par le dessus (normale Y) ; SMT « Intempéries (weathering) » | ✅ 🧪 |
| OUT | Banc « tous les types de shader » (5 murs UV, normal map calculée depuis la hauteur en pur Python) et banc « Intempéries » (asset socle / colonne / boule / caisse) ; 2 entrées Exemples | ✅ 🧪 |
| UI | Curseurs sans effet grisés selon la couche (Pente, Portée, Relief) | ✅ |
| CODE | test_grunge : même masque pour couleur / normale / displacement, ordre des normales après ▲ ▼, retrait = connexions EXACTES d'origine, sans normale d'origine, bump d'un autre outil au-dessus, projections, bancs 6 modes ; 4 sabotages vus | ✅ |
| DOC | GRUNGE.md §6, TESTS §40.50-40.55 | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Normale lisse : aiStateVector « Ns » mélangé avec la sortie d'un bump2d / aiNormalMap : espaces différents selon MtoA ? | Les deux sont des normales monde dans MtoA (à confirmer §40.51) ; repli : variable « N » |
| OUT | 🟠 | displacementShader partagé par plusieurs shading groups : la pile du shader A déplace aussi B | Rare (un displacement par asset) ; à signaler si vu ; parade future : dupliquer le displacementShader |
| OUT | 🟠 | Niveau 0.95 calé sur une hauteur 0..1 et aiDispZeroValue 0.5 ; une carte de hauteur dans une autre plage fait déborder ou disparaître l'enduit | Réglage « niveau du displacement » à ajouter si besoin (backlog) |
| OUT | 🟢 | Projection choisie à la pose seulement (pas de bascule après) | Retirer puis reposer la carte ; auto couvre le cas normal |

### Idées de micro-gains
- Carte de hauteur proposée toute seule : la source du displacement ou du bump de l'artiste (déjà trouvée par le
  code) pré-remplie dans Cartes ▾ > Hauteur.
- Bouton « Dehors / Dedans » sur Intempéries : coulures et terre en plus dehors, poussière seule dedans.

## Itération 0.37.0 - 2026-12-09 : Grunge en layers RGBA, cartes perso, enduit par hauteur

Demandes : « passe Grunge en layers RGBA, audite-le bien, avec la bump ; falloff nickel, noises ; pouvoir rajouter
des maps (custom maps de grunge ou n'importe quelle texture N&B) pour des doubles textures qui se blendent » ; image
d'un mur de briques enduit : « je veux pouvoir faire ce genre de chose avec mix de shader nickel ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Piles aiLayerRgba / aiLayerFloat par shader (P1), emplacements 2-8, échange pour l'ordre (S3), tassement au retrait, retour exact (I2) | ✅ 🧪 |
| OUT | Teinte = operation multiply du layer (libellé vérifié avant usage), repli aiMultiply si absent | ✅ 🧪 |
| OUT | Cartes perso par couche : N&B (masque), texture couleur (emplacement), hauteur ; triplanaire objet ; débranchées sans recréer de nœud | ✅ 🧪 |
| OUT | Couche Enduit : mélange par hauteur (bruits + creux de la carte de hauteur), bord net, relief au bord (P3 respecté : rien à rayons en amont) ; SMT « Mur enduit » | ✅ 🧪 |
| OUT | Crasse : AO + creux partagés (P2, corrige la v0.36.5) | ✅ 🧪 |
| OUT | Banc « murs enduits » : briques, hauteur et enduit générés (pur Python, pas de texture tierce dans un dépôt public), 3 dosages | ✅ 🧪 |
| UI | « Cartes ▾ » (pas de hauteur en plus : la fenêtre tient sur un portable), couches marquées carte / texture / hauteur / ancien format ; ⋯ Convertir | ✅ |
| CODE | test_grunge réécrit pour les piles : insertion, partage, curseur sans nœud, échange (mêmes nœuds), tassement, retour exact, cartes (mêmes nœuds remis), enduit + hauteur, multiply réel et repli, conversion v0.1, aperçu, rapport, banc (4 modes, noms ASCII) ; P3 testé sur tout l'amont du relief | ✅ |
| CODE | Simulation 2D du masque d'enduit sur les textures générées pour régler les dosages à l'œil avant Maya | ✅ |
| DOC | docs/GRUNGE.md §6 (architecture v0.2), skill grunge-arnold | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Nom de la sortie d'aiLayerFloat (outValue ?) ou du mode multiply différent selon MtoA | Sortie cherchée parmi des candidats ; mode vérifié par son libellé, repli ; le Rapport Grunge liste les vrais attributs |
| OUT | 🟠 | Carte de hauteur décalée de la texture des briques (autre projection, autre taille) : l'enduit ne suit pas les joints | Taille demandée à la pose ; même triplanaire objet que la démo ; à refaire en UV si la texture d'origine est en UV |
| OUT | 🟠 | Scènes avec couches v0.1 : la conversion retire puis repose (nœuds neufs) | Faite au premier ajout ou à la demande, jamais à l'ouverture ; un Ctrl+Z |
| OUT | 🟢 | Max 7 couches (8 emplacements, le 1er = l'original) | Comme avant ; message clair |

### Idées de micro-gains
- Cartes ▾ : glisser une image sur la fenêtre = carte N&B de la couche choisie.
- Carte de hauteur lue automatiquement si le shader a déjà un bump / displacement branché.

## Itération 0.36.8 - 2026-12-09 : banc d'essai Grunge (sol + cube)

Demande : « plein de scènes avec le sol et un cube pour tester et paramétrer plein de damage control ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | jerem_grunge/banc.py : plan pur (stations en grille, caméra qui regarde la station), construction (dalle + cube texturés, couche sur les deux, caméra par station, vue d'ensemble, ciel + soleil, rendu 1280x720 AA 4) ; une station ratée n'arrête pas les autres | ✅ 🧪 |
| UI | 3 exemples (couches / matériaux intelligents / vierge) et 3 entrées ⋯ dans Grunge, toujours derrière new_scene_safely | ✅ |
| CODE | test_grunge : banc construit sur le faux Maya dans les 3 modes, chaque station porte ses couches sur le cube ET le sol | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | 9 stations avec occlusion / courbure : IPR lente sur la vue d'ensemble | Regarder par la caméra d'une station (cam_…), ou une région de l'IPR |
| OUT | 🟢 | Couches non préparées (calcul au rendu) | « Préparer l'asset » sur un cube pour comparer |

### Idées de micro-gains
- Banc : bouton « station suivante » qui passe à la caméra suivante et sélectionne son cube.

## Itération 0.36.7 - 2026-12-09 : Wetness, relief des flaques au choix, aperçu du masque visible et en couleurs, météos

Demandes : « le bump à cocher dans la wetness, sur le sol uniquement en Y, pas par défaut » ; « voir le masque en
couleur dans le rendu, je ne le vois toujours pas » ; « l'exemple avec le bump au sol » ; « contact au sol avec le
cube, il y a une détection ? » ; « des presets de pluie réalistes, à cocher, qui adaptent les paramètres ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Relief des flaques : bump2d par shader, bumpValue = masque des flaques (sol seulement), posé sur la normale existante ; à cocher (sélection), jamais par défaut ; retiré / séché proprement | ✅ 🧪 |
| OUT | Aperçu du masque PAR LE SHADER (émission, le reste éteint, tout mémorisé et remis) : l'IPR recharge un attribut de shader à coup sûr ; mouiller termine d'abord un aperçu en cours | ✅ 🧪 |
| OUT | Aperçu Couleurs : R taches (murs), V coulures, B flaques | ✅ 🧪 |
| OUT | Contact au sol : c'était déjà le calque « Occlusion : creux mouillés » ; ajouté à l'exemple (« Contact au sol ») | ✅ 🧪 |
| OUT | 4 météos réalistes de plus ; rangée de boutons exclusifs « Météo » (la choisie reste allumée, couleur d'accent) | ✅ |
| CODE | dev/sim_wetness.py (aperçu, couleurs, relief, séchage avec relief) remplace l'ancien test de l'aperçu par SG ; preuve par sabotage : l'ordre fautif du séchage est détecté ; bornes des météos testées | ✅ |
| DOC | Skill audit-securite : sabotage = `python -B` + cache vidé | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Séchage d'un shader avec relief : la normal map d'origine pouvait être perdue (ordre de remise en place) | Trouvé à la relecture avant livraison ; relief retiré AVANT la remise en place ; test qui l'attrape |
| OUT | 🟠 | Force du relief non calibrée dans Maya (×3 sur bumpDepth) | Curseur de force ; TESTS §40.37 |
| OUT | 🟢 | Aperçu sur un shader référencé : attributs non modifiables | Sauté avec un message (Script Editor), les autres passent |

### Idées de micro-gains
- Wetness : survol d'un bouton Météo = aperçu des valeurs (intensité, flaques, coulures) en infobulle.

## Itération 0.36.6 - 2026-12-08 : salissure qui salit (et pas noir plein), variations grand / moyen / petit

Retour de Jérémie : « la salissure est noir noir noir et marche pas bien, la couleur, et les variations de noise
big medium small ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Couches « teinte » (Crasse, Saleté) : blendColors.color1 = aiMultiply(ce qu'il y a dessous, couleur) : la texture reste visible, assombrie et teintée ; Couleur… règle la teinte ; retirer une couche dessous recolle aussi la teinte | ✅ 🧪 |
| OUT | 3 bruits (x1/4, x1, x4 de la taille des taches) dosés par 3 curseurs, moyenne normalisée (aiAdd x2 + aiRange) ; relus depuis les nœuds | ✅ 🧪 |
| UI | Une seule ligne « Variations (grand · moyen · petit) » ; liste des couches un peu plus basse : la fenêtre tient sur un portable (audit G4) | ✅ |
| CODE | test_grunge : teinte branchée sur la texture, couleur réglée, variations relues, normalisation, retirer dessous | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Couches posées AVANT : pas de teinte ni de variations (les curseurs Variation n'agissent pas) | Couleur retombe sur l'ancien réglage ; Retirer puis reposer |
| OUT | 🟢 | 2 bruits de plus par couche : un peu plus de calcul en IPR | Bruit = peu coûteux devant l'occlusion / la courbure |
| CODE | 🟢 | En réorganisant la grille des curseurs, elle n'était plus ajoutée à la fenêtre (vu sur capture, pas par l'audit) | Relire la capture à chaque changement de fenêtre (DESIGN §9) |

### Idées de micro-gains
- Grunge : préréglages de teinte (suie, boue, rouille sèche, poussière de béton) à côté de Couleur….

## Itération 0.36.5 - 2026-12-08 : Grunge, Retirer réparé, Ctrl+Z, couche Crasse (occlusion)

Retours de Jérémie : « le bouton Retirer de Grunge ne marche pas et Ctrl+Z fait crasher Maya » ; « juste un truc
avec l'occlusion ambiante et la curvature, un peu stylé, qui rajoute du noir sali ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Retirer : ne supprime plus les nœuds partagés (3 des 5 n'étaient pas protégés) ; test qui reproduisait le bug (poussière + coulures partagent la normale) | ✅ 🧪 |
| OUT | Retirer : débranchement avant suppression ; contrôle « aucune connexion fantôme » dans le test | ✅ 🧪 |
| OUT | Fenêtre Grunge relue après Undo / Redo (scriptJobs tués à la fermeture) | ✅ 🧪 |
| OUT | Couche Crasse (occlusion) : aiAmbientOcclusion inversé + aiCurvature propre + aiAdd, bruit, rampe ; portée -> farClip ; préréglage « Sali (occlusion) » | ✅ 🧪 |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Crash sur Ctrl+Z : cause NON vue dans Maya. Piste : nœuds recréés par l'annulation pendant l'IPR (déjà vu avec la Pluie v0.13) | Moins de nœuds supprimés (partagés gardés), débranchement d'abord ; demander à Jérémie : IPR ouverte ? log de crash Maya |
| OUT | 🟠 | Occlusion + courbure = rayons en plus : IPR plus lente | samples 3 ; idée : mode « aperçu rapide » (samples à 1 pendant l'IPR) |
| OUT | 🟢 | aiAdd / aiAmbientOcclusion absents d'un vieux MtoA | type_dispo() : message clair, couche non posée ; le Rapport Grunge liste les attributs |

### Idées de micro-gains
- Grunge : bouton « aperçu rapide » qui baisse les samples des courbures / occlusions pendant l'IPR, remis au rendu.

## Itération 0.36.4 - 2026-12-08 : Asset propre, tout dans un seul fichier

Demande : « si je sélectionne plein de trucs, je ne peux pas tout exporter en un ? ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Case « Tout dans un seul fichier » : copies regroupées sous un groupe (disposition gardée), ensemble posé en 0,0,0, freeze, noms, export ; toutes les copies suivies et supprimées même en cas d'erreur ; position de CHAQUE original vérifiée | ✅ 🧪 |
| UI | Une ligne « N assets » (double-clic : les sélectionne tous), nom deviné du groupe parent commun, modifiable ; « Rotation à garder » grisé dans ce mode (chacun garde la sienne) ; gros bouton « EXTRAIRE EN UN SEUL FICHIER » | ✅ |
| CODE | Scène simulée : caisse (dans un groupe) + tonneau (racine) dans un fichier, ensemble en 0,0,0, scène identique ; un échec au milieu laisse la scène propre ; tests purs (nom deviné, plan, nom choisi) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Freeze du groupe : les transforms de chaque asset sont figés dans la géométrie (normal pour un export propre) | Dit dans l'infobulle ; un fichier par asset si besoin de garder les transforms |
| OUT | 🟢 | Deux assets de même nom dans le fichier : le 2e prend un numéro | Nommer les assets avant, ou Nomenclature |

### Idées de micro-gains
- Un seul fichier : option « un sous-groupe par asset » nommé d'après l'asset (déjà le cas : chaque copie garde son nom).

## Itération 0.36.3 - 2026-12-08 : Origine bouge vraiment l'objet, rotations à garder dans Asset propre

Retours de Jérémie : « Origine bouge LE pivot et pas le mesh » ; « le pivot doit aller en 0 0 0 même si les
transforms sont freezés » ; « Origine dans la barre du haut » ; « dans l'export, choisir les rotations à garder
(X coché par défaut, assets Sketchfab) ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Origine : translate verrouillés déverrouillés le temps du clic puis remis ; 2e méthode (translate écrit via la matrice du parent) si Maya ignore le déplacement ; pivot vérifié en 0,0,0 ; raison dite sinon (contraint, animé) | ✅ 🧪 |
| OUT | Origine : enfant + groupe sélectionnés -> seul le groupe bouge (avant : l'enfant bougeait 2 fois) | ✅ 🧪 |
| OUT | Asset propre : rotation à garder par axe (X par défaut), le reste à 0 avant le freeze ; ancien « ne pas remettre droit » repris (tout gardé) | ✅ 🧪 |
| UI | Colonne Rotation (actuelle, et dans le fichier en infobulle) ; rangée « Rotation à garder : X Y Z » | ✅ |
| UI | Bouton Origine dans la barre : ajouté UNE fois aux barres existantes (retiré = ne revient pas ; barre pleine = rien) | ✅ 🧪 |
| CODE | dev/sim_origin.py (vraies matrices : groupe tourné + échelle, verrou, enfant + groupe, pire cas « Maya ignore ») : échoue avec l'ancien code, passe avec le nouveau ; scène simulée Asset propre : statue X -90 / Y 25 dans 3 réglages ; tests purs | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Rotation gardée par axe = valeurs d'Euler : sur un asset tourné sur 2 axes, garder X seul peut donner une orientation inattendue (ordre de rotation) | Colonne Rotation + infobulle « dans le fichier » ; TESTS §40.29 |
| OUT | 🟠 | Cause exacte du bug Origine non vue dans Maya (verrou supposé) | Le nouvel Origine vérifie et dit la raison : Jérémie colle le message s'il échoue |
| OUT | 🟢 | Translate animé : l'objet revient au changement d'image | Signalé (« supprime les clés ») |

### Idées de micro-gains
- Asset propre : détecter « asset Sketchfab » (X à ±90) et cocher X tout seul, sinon le décocher.

## Itération 0.36.2 - 2026-12-08 : Asset propre n'écrase plus rien, nom de fichier au choix

Retour de Jérémie : « je veux pouvoir choisir le nom du fichier, là c'est possible que deux assets s'écrasent ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Jamais d'écrasement par défaut : fichier existant -> nom suivant libre (_2, _3...), fenêtre ET recette ; écraser = option ⋯ / paramètre d'étape | ✅ 🧪 |
| UI | Nom de fichier modifiable (double-clic, colonne Fichier) ; état « nouveau » / « existe : renommé » / « sera écrasé » (rouge) ; aide sous le tableau ; statut « N nom(s) changé(s) pour ne rien écraser » | ✅ 🧪 |
| CODE | Tests purs (jamais d'écrasement, option écraser, nom choisi + doublons) ; scène simulée : 2e export = Barrel_2.ma et le 1er fichier intact | ✅ |
| DOC | Skill audit-securite : famille « Écrasement » ajoutée à la grille | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟢 | Noms tapés oubliés à la fermeture de la fenêtre | Voulu (un nom vaut pour cet export) ; à garder par asset si Jérémie le demande |
| OUT | 🟢 | Beaucoup de Rock_grp_2, _3 si on réexporte souvent | Option « Écraser » pour mettre à jour exprès un fichier |

### Idées de micro-gains
- Nom de fichier proposé depuis un motif (« {asset}_v{nn} ») réglable dans Paramètres.

## Itération 0.36.1 - 2026-12-08 : recettes qui demandent au lieu de bloquer, passe « problèmes sérieux », audit du code

Retour de Jérémie (v0.36.0) : Recettes ▾ > Asset propre pour export -> « arrêté : aucun dossier d'export ».
Puis : « j'espère qu'il n'y a pas d'autres trucs du genre », « reclean tout, je ne dois pas avoir de problème
sérieux », « monte les checks récursifs avec un skill spécialisé, constructif, qui souligne de vrais bugs ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Recette Asset propre sans dossier : sélecteur de dossiers (dernier, sinon dossier de la scène, sinon projet), choix retenu (fenêtre + recettes + récents ▾) | ✅ 🧪 |
| OUT | Même famille, en passant en revue toutes les étapes : Save +1 continue après « Enregistrer sous » ; l'étape Export par Asset demande le dossier ; Texture Builder ouvre le sélecteur ; Anti-tiling charge Arnold | ✅ 🧪 |
| OUT | Perte de scène : Crash Test jetait la scène si « Enregistrer sous » était annulé ; 2 labos Grunge ouvraient une scène neuve sans question -> maya_utils.new_scene_safely() ; open_example protégé lui-même | ✅ 🧪 |
| OUT | Ctrl+Z : 20 blocs d'annulation vérifiés ; Grunge ne refermait pas le sien si la fenêtre était fermée en plein glissé | ✅ 🧪 |
| OUT | Sélection vide : l'étape Smart Assign « seulement la sélection » assignait toute la scène ; une recette qui partirait sur toute la scène faute de sélection demande confirmation | ✅ 🧪 |
| OUT | Fichiers : suppression protégée (Checklists, StandIn Tools) ; Annuler ne plante plus le labo Grunge perfs (bug créé par le 1er correctif, trouvé à la passe suivante) | ✅ 🧪 |
| CODE | dev/audit_code.py branché dans check.py : 12 règles tirées des bugs du jour, remède affiché pour chaque défaut, auto-test 11 cas (mauvais code détecté, code réparé silencieux), 0 faux positif sur 100 fichiers | ✅ |
| CODE | Vérifiés sans défaut : scriptJobs (parent= ou kill), ouvertures forcées (question avant, ou Maya de fond), suppressions de fichiers | ✅ |
| DOC | Skill audit-securite : passes récursives jusqu'à zéro, grille des familles de bugs déjà payés, chaque bug -> règle ; CLAUDE.md étape 6 | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟢 | Maya sans interface (batch) : pas de sélecteur ni de question | Étape arrêtée avec un message ; renseigner le dossier dans l'étape |
| CODE | 🟢 | Une règle d'audit trop large finirait ignorée | Auto-test « code réparé = silence » ; « # audit-ok: raison » seulement pour un faux positif justifié |
| DOC | 🟢 | Les scripts de mise à jour des docs faisaient des remplacements sans vérifier (section AMELIORATIONS perdue ce matin) | Toujours vérifier chaque remplacement (assert), relire le diff des docs avant commit |

### Idées de micro-gains
- Toute étape qui a besoin d'un dossier / fichier le demande (règle FLUX1 de l'audit) : généraliser aux outils.
- Raccourci clavier par recette épinglée (Ctrl+1..9).

## Itération 0.36.0 - 2026-12-08 : fil animé dans Enchaînements, passe d'audit

Demandes : « mets le fil animé dans Enchaînements en attendant » ; « refais une passe d'audit ».

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Enchaînements : une borne par étape (numérotée, liste en infobulle), allumée pendant le lancement par un simple dessin (pas de minuteur pendant que Maya travaille), impulsion finale jusqu'à la dernière étape faite | ✅ 🧪 |
| CODE | `ui/fil.py` : N bornes (segments en vague), pur testé (segments, point) ; erreurs du fil jamais remontées au lancement | ✅ |
| CODE | Audit du code du jour (fusion Asset propre, rapport, fil) : check + audit UI + test du singe + pyflakes + vermin propres ; 2 finitions (historique d'annulation du rapport, impulsion d'un lancement vide) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟢 | Recette de 30 étapes : bornes serrées | Rayon réduit, numéros masqués au-delà de 14, liste en infobulle |

## Itération 0.35.0 - 2026-12-08 : rapport Grunge pour itérer à distance

Demande : « un générateur de rapport dans Maya pour itérer sur le Damage Control de Maya ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Grunge > Rapport… : note de l'artiste + versions + nœuds / attributs Arnold réellement présents (et la vraie liste d'attributs quand l'un manque) + énumérations (coordSpace, output…) | ✅ 🧪 |
| OUT | Par shader sélectionné : source d'origine sous la pile (texture = nom de fichier seul), couches, réglages relus, nœuds absents, liens cassés comparés au plan de spec.py | ✅ 🧪 |
| OUT | Rendu de la vue (PNG + temps), masques de chaque couche en option (aperçu aiFlat puis retour, un Ctrl+Z), dernier tableau de grunge_perf | ✅ 🧪 |
| UI | Dossier ouvert, texte copié, zip prêt à envoyer ; erreurs internes notées dans le rapport au lieu de l'arrêter | ✅ 🧪 |
| CODE | Tests : attributs attendus, markdown, anonymisation, couche saine = 0 lien cassé, lien coupé détecté (graphe simulé) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Chemin studio dans un rapport envoyé | Seuls les noms de fichiers ; dossier du rapport dans le dossier perso |
| OUT | 🟢 | arnoldRender / writeImage différents selon MtoA | Erreur notée dans le rapport, le reste est écrit |
| OUT | 🟢 | Rendu long sur une grosse scène | Case « Rendre la vue » décochable ; résolution 640x360 |

### Idées de micro-gains
- Rapport : bouton « Comparer avec le précédent » (ce qui a changé entre deux itérations).
- Rapport : mêmes rapports pour Breakup Edges et Wetness (même squelette).

## Itération 0.34.0 - 2026-12-08 : Asset propre, Scene Doctor sur la sélection

Fusion de la branche `claude/export-asset-propre` (Asset propre, Scene Doctor sur la sélection, Recettes ▾), plus
le fil animé demandé : « des connecteurs comme ça dans la toolbox… le faire dans l'interface du Labo, le plus
lightweight possible ».

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Labo : fil SCRIPT → SCÈNE ; une impulsion lumineuse le parcourt après LANCER (vert OK, rouge erreur) | ✅ 🧪 |
| CODE | `ui/fil.py` réutilisable : bouge 0,8 s puis minuteur arrêté, halo pré-dessiné (pas de flou Qt), arrêt si caché, coût imprimé (ms / image) ; ~0,2 ms / image hors Maya | ✅ |
| UI | Paramètres > Interface > Animations (coupe tous les fils) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟢 | Animation qui ralentit l'IPR / le viewport | Ne tourne que < 1 s après une action ; coût imprimé ; case Animations |
| UI | 🟢 | Bureau à distance : images saccadées | Décocher Animations |


Demande : « quand je clique sur un asset ou un groupe d'asset je peux le clean que lui au lieu de la scène ;
une recette clean niveau nom / nomenclature, export pivot au centre et réexport Maya où je veux ; même si l'asset
est positionné dans le monde ; ça ne doit PAS changer la position de l'asset dans la scène, uniquement dans
l'export ; garde les textures, export à la taille de la scène, clean les transforms, pivots ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Asset propre : chaque racine sélectionnée exportée via une COPIE (dupliquée, sortie du groupe à sa taille monde, déverrouillée, sans namespace, sans historique, remise droite, pivot bas-centre ou centre en 0,0,0, freeze, pivots propres, noms + nomenclature, shapes renommées, groupes vides retirés), puis copie supprimée | ✅ 🧪 |
| OUT | Shaders / SG renommés à la nomenclature et chemins de textures absolus (ou copiés dans textures/, tuiles UDIM comprises) UNIQUEMENT dans le fichier : renommage défait juste après l'écriture | ✅ 🧪 |
| OUT | Vérification après chaque asset : matrices monde de l'original (racine + enfants, par UUID) comparées avant / après ; le statut dit « original intact (vérifié) » ou passe au rouge | ✅ 🧪 |
| OUT | Un asset en échec (freeze impossible, verrou...) est signalé, les autres continuent ; copie toujours supprimée, noms toujours remis (finally) | ✅ 🧪 |
| OUT | Scene Doctor : « seulement la sélection » coché par défaut et retenu ; textures et nomenclature suivent la sélection ; statut qui dit la portée | ✅ 🧪 |
| OUT | Enchaînements : étape « Asset propre » + recette « Asset propre pour export » ; « tout réparer (sûr) » limitable à la sélection | ✅ 🧪 |
| UI | Fenêtre Asset propre : sélection vivante (tableau asset / fichier / « nouveau » ou « sera écrasé »), dossier « ... » + ▾ récents + glisser-déposer, recette en cases, un seul gros bouton qui compte les assets | ✅ |
| CODE | Mini-scène simulée `dev/sim_extract.py` (lancée par check.py) : 3 assets dont un cassé, homonyme à la racine, 2e passe sans nomenclature ; scène comparée avant / après | ✅ |
| CODE | Tests purs : pivot bas / centre, noms de fichiers uniques, racines les plus hautes, plan d'export, matrices, textures homonymes, tuiles UDIM, ligne de statut, recette | ✅ |
| DOC | Fiche registre écrite pour l'artiste, TESTS §40 | ✅ |

Déjà sur la sélection avant cette itération (vérifié, rien à changer) : Model Check (sélection + enfants, sinon
scène), Renamer (idem), Noms propres (idem). History / Freeze / Pivots / Origine : sélection seulement, et
volontairement PAS « toute la scène » à vide (un freeze de toute la scène par erreur casserait un décor).

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Un plantage de Maya PENDANT l'export laisserait un nom de shader ou la racine homonyme renommés (« _JTBtmp ») | Renommages faits au dernier moment et défaits dans un finally ; noms d'origine dans le Script Editor ; TESTS §40.6 |
| OUT | 🟠 | Freeze d'une hiérarchie avec instances ou parent cisaillé : freeze refusé par Maya | L'asset passe en échec (statut orange), les autres continuent ; la scène n'a rien |
| OUT | 🟠 | Asset skinné / blendshape : la copie garde la pose du moment, plus de déformeur | Voulu pour un asset de bibliothèque ; signalé TESTS §40.10 |
| OUT | 🟠 | exportSelected de Maya peut embarquer un node inattendu (contraintes, expressions désactivées ; à confirmer) | Copie sans connexions entrantes ; à regarder dans le .ma (TESTS §40.2) |
| OUT | 🟢 | Textures aiImage non traitées (seulement les nodes « file ») | Dit dans la fiche ; à ajouter si Jérémie en a |
| OUT | 🟢 | Chemins relatifs « à côté du .ma » : Maya résout les relatifs depuis le PROJET, pas depuis le fichier | Choix : copie dans textures/ + chemin absolu vers la copie (fiable partout où le dossier a le même chemin) ; Path Mapper pour changer de serveur |
| CODE | 🟢 | Scene Doctor : la portée était un état global qui pouvait fuir vers la Checklist | Remise à « toute la scène » après chaque analyse / réparation |

#### Audit global (même itération, demandé par Jérémie)
Outils : audit UI complet (44 fenêtres : 0 erreur, 6 avertissements dont 1 corrigé : question trop longue),
test singe (678 clics, 0 bug), pyflakes (seulement d'anciens correctifs volontaires de Thumb Cam / Roughness
Gamma), vermin 3.7, recherche des modules qui modifient la scène sans Ctrl+Z, relecture des captures.

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Export par Asset : « Optimize Scene Size » lancé sur TOUTE la scène à chaque export, sans prévenir (shaders non assignés supprimés, aperçus Shader Preview / Thumb Cam cassés) -> option ⋯ décochée par défaut, étape d'Enchaînements comprise | ✅ |
| OUT | Export par Asset : chemins de textures passés en absolu pour de bon, en dizaines de Ctrl+Z -> un seul Ctrl+Z | ✅ |
| OUT | Shader Preview : coloriser / remettre = des centaines de pas d'annulation -> un seul Ctrl+Z | ✅ |
| OUT | Asset propre : namespaces retirés aussi du réseau de shading (fichier seulement) ; un dossier interdit n'affiche plus d'erreur Python ; « un fichier par enfant » saute caméras et lights | ✅ 🧪 |
| UI | Question du Scene Doctor accordée à la sélection ; question d'Asset propre raccourcie (<= 60 car.) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Shader Preview colorise la scène dès l'ouverture de la fenêtre (contraire à la charte « rien à l'ouverture ») | Comportement d'origine voulu ? Question à Jérémie, pas changé |
| OUT | 🟢 | Shader / file RÉFÉRENCÉ : Maya refuse de le renommer, son namespace reste dans le fichier | Message au Script Editor ; importer la référence d'abord |
| CODE | 🟢 | Thumb Cam / Roughness Gamma : fonctions redéfinies (anciens correctifs empilés) | Déjà au backlog (fusion des patchs v1.5) |

#### Recettes à portée de clic + ré-audit (même itération)
Demande : « je vois la recette dans la zone recette ? ça doit être accessible facilement pour batcher des
scripts qui s'enchaînent ». La recette était déjà dans Enchaînements (★), mais il fallait ouvrir la fenêtre.

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Menu « Recettes ▾ » dans la barre du haut : toutes les recettes, un clic = lancée sur la sélection sans fenêtre, « Ouvrir Enchaînements » en bas | ✅ 🧪 |
| UI | Épingle de recette (id « chain:<nom> ») : bouton « ▶ Nom… » dans la barre, comme les autres gestes ; depuis Recettes ▾ > Épingler, ou « 📌 Épingler dans la barre » dans Enchaînements (barre mise à jour tout de suite) | ✅ 🧪 |
| OUT | Asset propre : la fenêtre ne se rafraîchit plus au milieu d'un lot (la sélection passe par la copie) ; message clair si un homonyme référencé bloque le nom de la racine | ✅ |
| UI | Question de Render Layers raccourcie (<= 60 car.) | ✅ |
| CODE | Ré-audit : check OK, audit UI 44 fenêtres 0 erreur, singe 680 clics 0 bug, vermin 3.7, scène simulée OK, relecture complète du diff | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟢 | Recette renommée : son épingle disparaît de la barre | Ré-épingler (Recettes ▾ > Épingler) ; backlog : suivre par fichier plutôt que par nom |
| OUT | 🟢 | Recette lancée depuis la barre sur une mauvaise sélection | Un seul Ctrl+Z ; snapshot auto si une étape est risquée (comme la fenêtre) |

### Idées de micro-gains
- Raccourci clavier par recette épinglée (Ctrl+1..9 dans la toolbox).
- Asset propre : Thumb Cam en option, vignette .jpg à côté de chaque fichier (bibliothèque prête d'un clic).
- Asset propre : clic droit dans l'Outliner > « Extraire propre vers le dernier dossier » (zéro fenêtre).
- Asset propre : nom de fichier sans suffixe de type (Rock.ma plutôt que Rock_grp.ma), au choix.
- Asset propre : ouvrir le fichier écrit dans une nouvelle instance de Maya pour vérifier (sans quitter le décor).
- Scene Doctor : la portée affichée dans l'en-tête de la liste (« Sélection : Crate_grp »).

## Itération 0.33.0 - 2026-12-08 : Grunge, un « Damage Control » pour Maya / Arnold (v0.1)

Demandes : « l'outil doit être à côté de la toolbox, un truc un peu comme Damage Control » ; « le script doit me
demander où je veux exporter » ; « l'architecture de comment l'OSL peut nous aider, des règles précises tirées
des builders » ; puis l'export Damage Control : « une super visualisation… build des labos… interface super UI et UX ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Nouveau paquet `jerem_grunge` à côté de la toolbox, outil **Grunge** (Shading) : 7 matériaux intelligents `SMT_` (métal rouillé, métal peint usé, béton sale, brique ancienne, bois abîmé, plâtre vieilli, entrepôt poussiéreux) + 8 couches seules, posés en un double-clic sur le shader de la sélection | ✅ 🧪 |
| OUT | Couches par-dessus le shader de l'artiste (blendColors sur couleur / rugosité / métal, un seul BSDF), relief chaîné sur sa normal map ; Retirer recoud, Tout retirer rend le shader exact | ✅ 🧪 |
| OUT | « Préparer l'asset » : distances aux bords / au haut / au bas de chaque îlot rangées dans un colorSet lu par Arnold (pré-passe à la Damage Control) ; sinon repli aiCurvature au rendu | ✅ 🧪 |
| UI | Fenêtre deux clics : bibliothèque à vignettes générées par le code (une ligne défilante), dosage léger / moyen / abîmé, couches du shader avec ▲ ▼, Voir le masque, Couleur, curseurs cm en échelle log, un glissé = un Ctrl+Z | ✅ 🧪 |
| OUT | Blender : `extraire_bibliotheque.py` demande le dossier d'export (fenêtre Blender, sinon console) | ✅ |
| OUT | Labos `grunge_perf.py` (5 constructions chronométrées) et `grunge_couches.py` (vitrine, un objet par SMT) | ✅ 🧪 |
| CODE | `dev/test_grunge.py` : graphe Maya simulé (insertion, ordre, retrait exact, nœuds partagés, aperçu, max 7), appelé par check.py | ✅ |
| CODE | check.py : mots interdits locaux (fichier non versionné), imports / design / reload couvrent `jerem_grunge` | ✅ |
| INST | Réinstaller recharge aussi `jerem_grunge` (installeur, launcher, raccourcis) | ✅ 🧪 |
| DOC | `docs/GRUNGE.md` : règles P / C / I / S / E / A / O avec leur origine, verdict OSL, architecture réelle, roadmap ; OSL reçus triés par licence ; skills `grunge-arnold`, `blender-vers-arnold` à jour, nouvelles `labo-maya`, `ui-toolbox` | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Noms d'attributs MtoA non vérifiés (aiCurvature, aiUserDataColor, aiStateVector, aiNoise.coordSpace) | `_set` saute un attribut absent sans casser ; Diagnostic dans ⋯ ; TESTS §39 |
| OUT | 🟠 | Shader partagé par plusieurs assets : la couche touche tous | La carte cible affiche le nombre d'utilisateurs |
| OUT | 🟠 | colorSet non exporté au rendu (aiExportColors) | Posé par Préparer ; repli sur courbure si absent |
| OUT | 🟢 | Glass_ShopWindowSticker renommé (nom de prod retiré) : ses 4 textures sont à rebrancher | Dit à Jérémie ; Shader Library signale les textures manquantes |
| CODE | 🟠 | Contenu commercial Damage Control recopié par erreur | Notes hors dépôt ; nos propres valeurs ; règle dans la skill blender-vers-arnold |

### Idées de micro-gains
- Grunge : bouton « même chose sur tous les shaders de l'asset » (un clic au lieu d'un par shader).
- Grunge : mémoriser le dernier SMT + dosage et le proposer surligné à l'ouverture.
- Grunge : « Préparer l'asset » automatique au premier ajout si le mesh est petit (< 50 k faces).

## Itération 0.32.0 - 2026-12-07 : animer d'un coup aussi le Fog 3D et la Brume, timeline fluide, curseurs lisibles, lumière de la scène

Demandes : « fais pareil pour le fog 3D et la brume » ; « attention aux sliders : on ne voit pas les
démarcations » ; « on peut régler le fait qu'elle prenne la lumière ambiante ? c'est surtout grâce à l'area » ;
« quand je bouge le slider de ma timeline il aime pas » ; « et surtout anti-crash ».

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Curseurs contrastés PARTOUT (fenêtres Qt et fenêtres Maya habillées) : rainure sombre bordée, remplissage couleur d'accent, poignée claire ; grisés quand inactifs | ✅ |
| OUT | Fog 3D : fogs retrouvés dans les groupes ; [ANIMER LES FOGS] (vitesse au hasard + décalage + seed), brumes de la démo Labo comprises | ✅ 🧪 |
| OUT | Fog 3D : Direction (0° = le sens d'origine) ; [Reprendre mes fluides] : ton fog_procedural.ma importé passe sous la fenêtre, ses clés deviennent l'expression à la MÊME vitesse | ✅ 🧪 |
| OUT | Fog 3D : les fogs de la 0.30 sont mis à niveau tout seuls (attributs + expression), réglages gardés | ✅ 🧪 |
| OUT | Brume 3D (Labo) : marqueur, décalage, direction du vent ; animée par Fog 3D | ✅ 🧪 |
| OUT | Fog Card : « Lumière de la scène » (0 à 2) : combien la nappe prend ciel / soleil / area ; branché aussi sur les cartes d'avant | ✅ 🧪 |
| OUT | Fog Card : timeline fluide : l'expression est coupée en deux, 9 lignes suivent le temps au lieu de 34 ; les cartes d'avant passent au format léger (ANIMER, ou ⋯ > Timeline plus fluide) | ✅ 🧪 |
| CODE | Anti-crash par objet : un objet verrouillé / référencé est sauté (Script Editor), les autres sont traités | ✅ |
| CODE | Simulation : 17 cas Fog 3D (groupes, noms en double, fluide à clés, brume, verrou) + allègement de carte | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Expression « réglages » non toujours évaluée : un rendu qui ne la tirerait pas | Arnold lit les attributs (tirage DG) ; TESTS §38.4 rendu batch ; sinon ⋯ > Mettre à jour le shader |
| OUT | 🟠 | Reprendre un fluide supprime ses clés d'origine de texture | Vitesse recalculée sur les clés 1001 -> 1193 ; un Ctrl+Z les rend |
| OUT | 🟢 | IPR ouverte : chaque image de la timeline relance un rendu | Normal ; fermer l'IPR pour scrubber vite |

### Idées de micro-gains
- Fog Card : « Lumière de la scène » aussi en case « toutes les cartes » via un preset Jour / Nuit.
- Fog 3D : bouton « Coller au sol » (rappel) ; afficher la vitesse tirée dans la Channel Box en évidence.

## Itération 0.31.1 - 2026-12-07 : ré-audit Fog Card (animer d'un coup)

Demande : « tu as ré-audité pour être sûr que tout marche bien ? ». Le code de la 0.31.0 a tourné contre une
mini-scène simulée (groupes, sous-groupes, noms en double, shape sélectionnée, mesh avec Orig, vieille carte) :
15 cas, 2 défauts trouvés et corrigés, 3 risques levés.

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Corrigé : deux cartes de même nom dans deux groupes recevaient le MÊME tirage (bougeaient ensemble) | ✅ |
| OUT | Corrigé : une sélection SANS carte (une caméra...) animait toute la scène ; maintenant rien, avec un message | ✅ |
| OUT | ANIMER respecte la case « toutes les cartes de la scène » | ✅ |
| OUT | Carte d'un ancien outil sans décalage / dérive : message « ⋯ > Mettre à jour le shader des cartes » au lieu d'un échec muet | ✅ 🧪 |
| CODE | Corrigé : la protection anti-crash de la lecture des cartes avait sauté (décorateur déplacé par erreur) | ✅ |
| CODE | Recherche des cartes en UN appel Maya (ls dag) : plus de ralenti en cliquant dans le viewport avec un gros groupe sélectionné ; noms en double sans erreur « plus d'un objet » | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟢 | Renommer ou déplacer une carte change son tirage | Relancer ANIMER (même seed) : les autres ne bougent pas |
| CODE | 🟢 | La mini-scène simulée n'est pas Maya | TESTS §37 à faire dans Maya ; 🧪 maintenu |

## Itération 0.31.0 - 2026-12-07 : Fog Card : retrouver ses anciennes cartes et les animer d'un coup

Demandes : « est-ce que ça peut reconnaître mes fog cards dans la scène, ou d'un groupe que je sélectionne, ou
des meshes que je sélectionne, et appliquer l'animation à toutes dans l'axe que je veux ? » ; « mes cartes sont
posées depuis longtemps, je veux juste rajouter l'animation sur toutes d'un coup ; une vitesse au hasard entre
certaines, ce serait sympa » ; « ça crée de l'offset ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Cartes reconnues dans la sélection ET dans les groupes sélectionnés (descendants), même marqueur que l'outil d'origine : les vieilles cartes sont retrouvées | ✅ 🧪 |
| OUT | [ANIMER LES CARTES] : sélection, groupes ou toute la scène ; vitesse au hasard entre deux bornes + décalage de phase par carte ; seed | ✅ 🧪 |
| OUT | Tirage stable : le hasard d'une carte ne dépend que de son nom (ajouter une carte ne change pas les autres) | ✅ |
| OUT | Direction ↑ → ↓ ← ou un angle : sens où file le bruit dans la nappe (le contour ondule toujours sur place) | ✅ 🧪 |
| OUT | [Convertir en fog cards] : tes propres planes (ou leur groupe) deviennent des nappes, gardent place, forme et UV | ✅ 🧪 |
| UI | Case « Régler toutes les cartes de la scène » ; ligne « N carte(s) dans la scène · sélection : ... » | ✅ |
| CODE | Tests : dérive par angle, tirages (bornes, stabilité, seed), taille de carte devinée | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Une carte convertie a des UV tordus : la nappe suit les UV | Dit dans la doc ; Convertir = un Ctrl+Z |
| OUT | 🟢 | Animer toute la scène sans le vouloir (rien de sélectionné) | Message « N carte(s) animée(s) », un seul Ctrl+Z |
| OUT | 🟢 | Deux cartes au même nom court dans deux groupes = même tirage | Sans gravité (décalage identique) ; seed différente si gênant |

### Idées de micro-gains
- Fog Card : « Direction = vers la caméra » (angle deviné depuis la caméra de rendu).
- Fog Card : bouton « Désanimer tout » dans ⋯ (l'inverse d'ANIMER LES CARTES).

## Itération 0.30.0 - 2026-12-07 : Fog 3D, démo Labo « Brume 3D » (volumes + OSL), dossier de textures libre

Demandes : « une démo dans le Labo de ce qu'on peut sortir en OSL : du fog 3D optimisé, vraiment cool » ;
« j'ai aussi un fog procédural trop cool (fog_procedural.ma) : mets-le dans mes scènes, avec une scène
d'exemple » ; « les labs doivent montrer à quel point c'est bien : envoie niveau qualité » ; « je peux poser
le dossier de textures dans mon arbo locale ? ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Fog 3D (Lighting) : ton fluide procédural recréé à l'identique (réglages relevés dans le .ma, sans ses 120 plugins studio), posé sur la sélection en un clic | ✅ 🧪 |
| OUT | Fog 3D : Couleur, Densité, Taille du bruit, Détail, Couverture, Animation + Vitesse (1 = l'original) ; ⋯ > réglages d'origine | ✅ 🧪 |
| OUT | Exemples > « Fog 3D : une forêt dans la brume » (sapins, clairière, soleil à contre-jour, 1920x1080, AA 6) | ✅ 🧪 |
| OUT | Labo > « Brume 3D » : temple dans une nappe basse (volume natif) + nuage qui tourbillonne (densité en OSL, repli natif) ; qualité démo | ✅ 🧪 |
| OUT | Fog Card : le dossier choisi peut être le dossier textures lui-même ou son parent ; vignettes jamais prises pour des formes | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | aiOslShader : MtoA ne crée pas les entrées tant que le code n'est pas compilé | Détection par nom (param_X / X, outValue) ; sinon repli natif, message « Compile puis relance » |
| OUT | 🟠 | Rendus démo lents (qualité) | Dit dans la description ; AA 3 pour les essais |
| OUT | 🟢 | Un nom court du fluide absent d'une version | Repli sur le nom long ; jamais bloquant |

### Idées de micro-gains
- Fog 3D : « Coller au sol » (le bas du fluide à la hauteur du sol visé) et un preset « Brume de vallée basse ».
- Labo : rendu de vignette de chaque démo (image du résultat attendu) à côté du script.

## Itération 0.29.0 - 2026-12-07 : Fog Card ingéré (et simplifié)

Demande : « ingère mon outil EasyFogMaya », puis « simplifie : mes cartes prennent le lighting ambiant, une
normale qui fait un truc cool, l'animation en un paramètre, pas mille réglages, et ça doit marcher nickel en
background » ; « garde les maths derrière, juste quelques paramètres » ; « il ne doit pas crasher ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Fog Card (Lighting) : le moteur 1.7 repris tel quel (réseau vérifié dans Maya 2026 par Jérémie) | ✅ 🧪 |
| OUT | Fenêtre Qt courte : forme (galerie), CRÉER UNE CARTE, liste qui suit la sélection, puis Couleur, Densité, Relief, Animation (case), Vitesse, Bruit | ✅ 🧪 |
| OUT | Vitesse = un curseur pour tout le mouvement (contour + détail) ; 0.5 = valeurs d'origine. Bruit = le détail dans la nappe | ✅ |
| OUT | Éclairage ambiant : émission 0.3 -> 0.1 par défaut ; lumières dans la brume, industries et lueur retirées de l'outil (plus besoin d'area light) | ✅ 🧪 |
| OUT | Textures de secours générées (forme + sa normale, bruits, flowmap, bord) : l'outil marche sans le pack EasyFog | ✅ |
| OUT | Exemples > « Fog Card : nappes de brume dans un sous-bois » (atmosphère 0.0005 au lieu de 0.1 = mur blanc) | ✅ 🧪 |
| CODE | Chaque bouton / réglage gardé (jamais de fenêtre qui tombe) ; noeuds Arnold vérifiés AVANT de créer une carte | ✅ |
| CODE | Un glissé de curseur = un Ctrl+Z ; scriptJob de sélection tué à la fermeture | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Réseau jamais rendu dans Maya 2022 (vérifié 2026 + MtoA 5.5 par l'outil d'origine) | Noeuds vérifiés avant création ; message clair si MtoA est trop ancien |
| OUT | 🟠 | Rendu sur une autre machine : chemin des textures absent | Notes de l'outil ; ⋯ > Relier les maps au dossier |
| INST | 🟢 | Textures EasyFog (pack Unreal) : jamais dans le dépôt | L'outil lit ton dossier local ; textures de secours sinon |

### Idées de micro-gains
- CRÉER UNE CARTE devant la caméra active (au lieu de l'origine), à la distance du sol visé.
- Clic droit sur une forme : « remplacer sur toutes les cartes ».

## Itération 0.28.0 - 2026-12-07 : scène d'exemple Wetness

Demande : « une scène d'exemple avec la wetness, un sol et un cube, avec une light bien nickel ».

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Exemples > « Wetness : un sol et un cube sous la pluie » : sol 20 m, cube 2 m, shaders aiStandardSurface, mouillés avec le preset Averse (coulures par objet) | ✅ 🧪 |
| OUT | Éclairage pensé pour l'eau : ciel froid (reflets dans les flaques) + soleil rasant chaud à contre-jour, ombre douce (aiAngle 3) | ✅ 🧪 |
| OUT | exemple_cam basse face au soleil, déjà active ; rendu 1280x720, AA 5, spéculaire 3 | ✅ 🧪 |
| CODE | `wetness.build_example(preset)` réutilisable (Script Editor) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Soleil trop fort / trop faible selon l'exposition de la caméra | Intensité 3 réglée à l'œil sur l'exemple Breakup ; ajuster `soleil_lgt` |
| OUT | 🟢 | `lookThru` sans panneau actif (Maya en batch) | Dans un try : la caméra existe quand même |

### Idées de micro-gains
- Bouton « Scène d'exemple » directement dans le ⋯ de Wetness (ouvre l'exemple sans passer par Exemples).

## Itération 0.27.1 - 2026-12-07 : ré-audit « ça doit marcher »

Demande : « ré-audite tout, ça doit marcher » ; puis « le shader de Wetness est clean depuis le temps ? ».
Méthode : pyflakes sur tout le code (0 nom indéfini), relecture des chemins Maya ajoutés en v0.25-0.27 contre
l'API 2022 (stubs devkit Render Setup : setPattern / getPattern / setIncludeHierarchy / setFilterType présents),
noms d'attributs Arnold vérifiés sur le .ma de Jérémie (base_color = nom court, baseColor = nom long : les deux
marchent), test de bout en bout du Maya de fond du Rapport avec un faux mayapy.

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Rapport : le Maya de fond ne lance plus les userSetup (MAYA_SKIP_USERSETUP_PY) : ni toolbox ni scripts studio en double | ✅ 🧪 |
| OUT | Rapport : fichier ouvert même s'il lève des erreurs de lecture (plugin manquant) ; temps limite ; échec de lancement géré (bouton qui restait gris) | ✅ 🧪 |
| OUT | Rapport : mesh vide (polyEvaluate qui répond un texte) ne casse plus le relevé | ✅ |
| OUT | Enchaînements : un script peut importer ses voisins du même dossier | ✅ 🧪 |
| OUT | Recette Fin de journée : plus bloquée par une texture manquante (on sauve quand même) | ✅ |
| OUT | Wetness : curseurs qui relisent le widget, un glissé = un Ctrl+Z, erreurs affichées (avant : une annulation par pas) | ✅ 🧪 |
| OUT | Thumb Cam : curseurs qui relisent le widget | ✅ 🧪 |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | MAYA_SKIP_USERSETUP_PY ignorée avant Maya 2022 | Cible = 2022 ; sinon userSetup tourne en fond, sans fenêtre (lent mais sans casse) |
| CODE | 🟢 | Les exemples (constructeurs) ne tournent pas sous le faux Maya de check.py | Traces connues, relues à la main ; à valider dans Maya (TESTS §30.6) |

## Itération 0.27.0 - 2026-12-07 : recettes et scripts, Rapport de modifs, Render Layers par règles, Breakup temps réel

Demandes de Jérémie : « des recettes d'enchaînement et un cooker pour faire mes propres enchaînements de scripts »,
« des rapports de modifs légers et lisibles entre le fichier actuel et celui d'avant », « les render layers, ce
n'est pas assez procédural », « le breakup n'est pas temps réel du tout », « prévisualiser le masque sur le mesh ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Breakup : slots Qt qui relisent la valeur du widget (plus l'argument du signal, piège PySide2 « 0,40 ») | ✅ 🧪 |
| OUT | Breakup : chaque réglage est relu sur les noeuds (« Sur Rock_SH : relief 0.48 · usure 9 cm... ») ; refus de Maya affiché | ✅ 🧪 |
| UI | Breakup : [Voir en IPR] (l'usure ne se voit pas dans le viewport) et [Voir le masque] (noir / blanc via le Surface Shader Arnold du SG, shader intact) | ✅ 🧪 |
| OUT | Breakup : ⋯ Diagnostic (ce qui est trouvé, valeurs, attributs verrouillés) | ✅ 🧪 |
| OUT | Enchaînements : étape « Mon script » (.py / .mel, fonction run(selection) devinée, False = arrêt) | ✅ 🧪 |
| UI | Enchaînements : menu Mes scripts (dossier perso + Exemples), glisser un fichier sur la fenêtre, [▶ Tester l'étape], pastille ✔ / ! / ✖ par étape | ✅ 🧪 |
| OUT | Enchaînements : étapes Breakup Edges et Rapport de modifs ; 4 recettes (Usure, Fin de journée, Avant de livrer, Exemple MES scripts) | ✅ 🧪 |
| OUT | **Rapport de modifs** (nouvel outil) : objets suivis par UUID (renommés / rangés ailleurs reconnus), déplacements, topologie, assignations, shaders, textures, lumières, caméras, références, layers, réglages de rendu | ✅ 🧪 |
| OUT | Rapport : fichier d'avant lu par mayapy en fond (scène intacte), cache par date de fichier, version d'avant proposée d'office | ✅ 🧪 |
| UI | Rapport : 4 pastilles, familles dépliables, filtre, « Seulement les majeures », double-clic = sélectionner, export HTML (_rapports) et texte | ✅ 🧪 |
| OUT | Render Layers : **règles** par layer (motif de noms / groupe et contenu / lumières / tout -> état) écrites en collections à motif : les objets futurs suivent | ✅ 🧪 |
| UI | Render Layers : panneau Règles (compte d'objets touchés en direct, + Ma sélection devine le motif) | ✅ 🧪 |
| CODE | ~45 tests purs ajoutés (diff, motifs, règles, scripts, masque) | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Rapport : mayapy absent / lent / plugin MtoA long à charger | Message clair ; cache ; « Choisir un fichier » ; 20-60 s annoncés |
| OUT | 🟠 | Rapport : un objet recréé (nouvel UUID) apparaît en supprimé + ajouté | Repli par nom long ; documenté |
| OUT | 🟠 | Règles : setIncludeHierarchy absent selon la version de Render Setup | try/except ; la relecture vérifie ce que Maya rend |
| OUT | 🟠 | Règles : motif trop large (« * » sur tout, y compris caméras) | Compte d'objets en direct dans la fenêtre de règle |
| OUT | 🔴 | Enchaînements : un script d'un collègue lancé à l'aveugle | Signalé script par script à l'import ; fichiers seulement, jamais de code dans le JSON |
| OUT | 🟠 | Breakup : aperçu du masque oublié puis scène sauvée | Coupé à la fermeture de la fenêtre ; reclic coupe tous les aperçus de la scène |
| OUT | 🟢 | aiSurfaceShader absent (MtoA non chargé) | Message « MtoA chargé ? » |

### Idées de micro-gains
- Rapport : ouvrir le rapport de la veille d'un clic depuis l'Accueil.
- Règles : glisser une ligne du tableau vers le panneau Règles = règle par motif deviné.
- Enchaînements : « Nouveau script » qui crée un modèle run(selection) dans Mes scripts.

## Itération 0.26.1 - 2026-12-07 : Breakup Edges, réglage en direct fiabilisé

Retour de Jérémie : « dès que je fais un changement ça n'actualise pas ma valeur, je dois recliquer sur AJOUTER ? »

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Le réseau est retrouvé par ses branchements depuis shader.normalCamera, plus par son nom : shader dupliqué, renommé ou noeuds renumérotés par Maya (…_brk_bump1) réglés en direct | ✅ 🧪 |
| UI | Sélection sans breakup : la barre d'état le dit (« ces réglages serviront à AJOUTER ») au lieu de ne rien faire | ✅ 🧪 |
| CODE | Erreur pendant le réglage en direct : affichée + détail dans le Script Editor (avant : avalée en silence) | ✅ |
| CODE | Simulation hors Maya du flux complet (ajout, glissé, saisie, mix, preset, shader dupliqué) ; 1 test check.py | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Shader dupliqué SANS dupliquer le réseau : deux shaders sur le même breakup, en régler un règle l'autre | Signalé à Jérémie ; backlog : alerte « réseau partagé » |
| OUT | 🟠 | Cause réelle chez Jérémie pas encore confirmée dans Maya | Le message d'erreur dira désormais pourquoi |

### Idées de micro-gains
- Bouton « Séparer » : copie le réseau pour un shader qui le partage.

## Itération 0.26.0 - 2026-12-07 : Breakup Edges, mix et preset surligné

Demandes : « si je veux réduire l'effet drastiquement, je peux avoir un mix 0 à 1 ? », « je peux choisir de mettre
le mix ou non », « quand je sélectionne un mesh, me surligner le preset que je lui ai mis ».

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Case « Mix : doser tout l'effet de 0 à 1 » : cochée, elle fait apparaître le curseur Mix | ✅ 🧪 |
| OUT | Le mix multiplie intensité et arrondi ; à 0 plus d'effet mais les noeuds et les réglages restent | ✅ 🧪 |
| UI | Sélection d'un mesh : son preset est surligné (Léger / Moyen / Abîmé), sinon « Réglages perso » ; plusieurs shaders différents : listés | ✅ 🧪 |
| OUT | Un curseur touché ne change QUE ce réglage sur chaque shader sélectionné (avant : tous les réglages affichés étaient recopiés) | ✅ 🧪 |
| OUT | Un glissé de curseur = un seul Ctrl+Z (bloc d'annulation ouvert à l'appui, fermé au relâché) | ✅ 🧪 |
| CODE | Réglages d'avant le mix gardés sur le bump (jtbDepth / jtbRound / jtbMix) ; réseau 0.25 relu sans eux ; 10 tests | ✅ |
| UI | Bouton flat cochable surligné (style global `kind="flat"]:checked`) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| CODE | 🟠 | Bloc d'annulation ouvert au glissé et jamais fermé (fenêtre fermée en plein glissé) | Fermé au relâché ET à la fermeture de la fenêtre ; drapeau _drag |
| OUT | 🟢 | Un réseau 0.25 réglé en 0.26 reçoit les attributs jtb* au premier réglage | Ajoutés à la volée (_ensure_meta), relecture tolérante |
| OUT | 🟢 | Preset reconnu à 1 % près : un réglage retouché d'un cheveu affiche encore le preset | Voulu (arrondis des curseurs) |

### Idées de micro-gains
- Mémoriser ses propres presets (« Mon usure ») à côté des trois.
- Alerte « ce shader sert aussi à N autres objets » dans la carte cible.

## Itération 0.25.1 - 2026-12-07 : exemple Breakup Edges

Demande : « fais-moi un exemple comme dans la scène que je t'ai filée, et sur un cube aussi à côté ».

| Domaine | Amélioration | Statut |
|---|---|---|
| DOC | Exemple « Breakup Edges : bâtiment + cube » (Pipeline > Exemples), construit dans Maya | ✅ 🧪 |
| OUT | Bâtiment de 17 pièces sur UN shader (comme sa scène : plusieurs shapes, un SG) ; cube parti de lambert1 | ✅ 🧪 |
| OUT | Nom du shader créé : le suffixe _geo est retiré aussi (cube_geo -> cube_SH) | ✅ |

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟢 | Lumières / caméra de l'exemple pas idéales pour juger l'usure | Réglables ; l'IPR suffit pour comparer Léger / Moyen / Abîmé |

## Itération 0.25.0 - 2026-12-07 : Breakup Edges

Demande de Jérémie (fichier breakup_edges.ma) : « tu arriverais à le décortiquer pour me le mettre en tool, à
rajouter automatiquement dans un shader déjà fait ou pas fait ? »

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Réseau du fichier reconstruit à l'identique (aiCurvature, 2 aiNoise monde, aiLayerRgba, aiRange inversé, bump2d, aiRoundCorners) | ✅ 🧪 |
| OUT | Sur un shader existant (objets, faces, shaders, SG) ; objet sans shader : aiStandardSurface créé (nomenclature) | ✅ 🧪 |
| OUT | Normal map / bump déjà branché gardé sous le breakup ; Retirer la rebranche | ✅ 🧪 |
| UI | 6 curseurs en mots d'artiste (cm), préréglages Léger / Moyen (ton fichier) / Abîmé, réglage en direct | ✅ 🧪 |
| CODE | Moteur pur spec / values_from_attrs (aller-retour testé) ; 12 tests | ✅ |
| DOC | Fiche, TESTS §30 | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Bruits en espace monde : l'usure « glisse » si l'objet bouge (animation) | Comme le fichier d'origine ; option espace objet possible ensuite |
| OUT | 🟠 | Le fichier contenait le chemin OCIO du studio | Fichier non copié dans le dépôt (public) : seules les valeurs des noeuds sont reprises |
| OUT | 🟢 | Curseurs réglés en direct = une entrée d'annulation par pas | Comme Wetness ; Retirer remet tout d'un coup |

### Idées de micro-gains
- Même breakup partagé par plusieurs shaders (un seul réseau à régler).
- Masque d'usure aussi branché dans la rugosité ou la couleur (arêtes plus claires).

## Itération 0.24.0 - 2026-12-07 : Render Layers, simplifié et lu tel que Maya rend

Retour de Jérémie : « les render layers c'est un peu brouillon, tout ne marche pas très bien » (cochés : layers mal
lus, APPLIQUER casse, interface confuse ; choix : simplifier d'abord) ; et « FG / MG / BG ce n'est pas par défaut,
je crée ce que je veux ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Lecture par évaluation : chaque layer est affiché, les valeurs appliquées par Maya sont lues, retour au layer de départ | ✅ 🧪 |
| OUT | APPLIQUER : bug trouvé (`staticSelection.set` n'existe pas en 2022, l'outil retombait sur un motif par nom court) | ✅ 🧪 |
| OUT | Écriture : une collection JTB_ par objet changé, refaites dans l'ordre groupe -> enfant, puis relecture et vérification case par case | ✅ 🧪 |
| OUT | Aucun nom de layer imposé : colonnes = tes layers ; + Layer à ton nom (vide / tout visible / clay / matte) | ✅ 🧪 |
| UI | Un seul tableau : hiérarchie dépliable × layers, un bouton APPLIQUER, légende avec touches 1-6 | ✅ |
| UI | Clic sur un layer = l'afficher dans Maya ; clic droit = rendu oui/non, retirer JTB_, supprimer | ✅ |
| UI | « + » = groupe mélangé, point orange = autre shader, survol = détail | ✅ |
| CODE | Nouveau module `render_layers.py` (moteur pur + Maya + fenêtre) ; ancien Render Passes dans ⋯ | ✅ |
| CODE | 22 tests (états lus, hiérarchie, propagation, ordre des collections, vérification) | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Lecture lente sur une très grosse scène (un passage par layer) | Lecture à l'ouverture et sur ↻ seulement ; undo coupé pendant la lecture ; à mesurer en studio |
| OUT | 🟠 | Une collection à toi met un shader (clay) : repasser en Visible ne l'enlève pas | La vérification après APPLIQUER signale la case, qui reste ✎ |
| OUT | 🟠 | Membres lus via le layer legacy (editRenderLayerMembers) : un cas Render Setup non couvert | ⋯ > Copier ce que l'outil lit ; comparaison avec Render Setup demandée (TESTS §29) |
| OUT | 🟢 | Changer de layer pendant la lecture modifie l'affichage du viewport | L'outil revient toujours au layer de départ (finally) |

### Idées de micro-gains
- Glisser sur plusieurs cases pour les peindre du même état.
- Double-clic sur un nom de layer = rendre ce layer dans l'Arnold RenderView.
- Mémoriser les groupes dépliés d'une ouverture à l'autre.

## Itération 0.23.0 - 2026-12-07 : plus aucune grosse fenêtre cmds (passage Qt)

Demande de Jérémie : « finis le passage Qt, tous les outils bien rangés et/ou dans le Labo » puis « go fais le
passage Qt maintenant ». Les 4 dernières grandes fenêtres Maya (cmds) passent au gabarit Toolbox, moteur inchangé.

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| UI | SetDress Organizer : carte cible + verrou, onglets SetDress / Lighting, actions en grille, journal intégré | ✅ 🧪 |
| UI | Thumb Cam : onglets Caméra / Lumières / Sortie / Batch-Turntable, curseurs + champs, couleur de fond cliquable | ✅ 🧪 |
| UI | Texture Builder : la fenêtre s'ouvre tout de suite (plus de boîte « dossier » avant), liste colorée filtrable | ✅ 🧪 |
| UI | Material Unifier : onglets Nettoyage / Construction, noms éditables, autres candidats au clic droit | ✅ 🧪 |
| OUT | Texture Builder : choix du mode (mettre à jour / reconstruire / ignorer), promis par la fiche mais absent | ✅ 🧪 |
| OUT | Réglages mémorisés : Thumb Cam (tous), Texture Builder (dossier, colorspace, mode, options), Unifier (portée, options) | ✅ 🧪 |
| OUT | Texture Builder : glisser un dossier sur la fenêtre ; dossiers récents (▾) pour Texture Builder et Unifier | ✅ 🧪 |
| OUT | Compte rendu des moteurs (print) copié dans la fenêtre, la console garde tout | ✅ 🧪 |
| CODE | Moteurs intacts ; crochets `QT` (Organizer, Thumb Cam) ; anciennes fenêtres dans ⋯ (`show_cmds`, `launch_cmds`, `main_cmds`) | ✅ |
| CODE | `widgets.log_panel / run_logged / dot_icon` partagés ; `CMDS_WINDOW_TOOLS` réduit à Maya Clipboard | ✅ |
| CODE | check.py : les `kind=` de shadingNode du moteur ne sont plus pris pour des boutons | ✅ |
| INST | Crash Test rangé dans Labo 🧪 (banc d'essai), plus dans Pipeline | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Thumb Cam : la fenêtre Qt fermée sans closeEvent laisse le moteur lire des widgets détruits | `_qt_reset` sur `destroyed` + RuntimeError rattrapé : retour aux valeurs par défaut (trouvé par le test singe) |
| OUT | 🟠 | Texture Builder relit le dernier dossier à l'ouverture : lent sur un gros dossier réseau | Scan différé après l'affichage ; si gênant, passer à un bouton ↻ (à confirmer en studio) |
| OUT | 🟠 | Material Unifier analyse la scène à chaque ouverture / changement de portée | Même analyse que l'ancienne fenêtre (elle le faisait aussi) ; ↻ Analyser pour relire |
| OUT | 🟢 | Un réglage mémorisé surprend (ex. isoler la cible resté coché) | Les cases sont visibles dans leur onglet ; ancienne fenêtre dispo dans ⋯ |
| CODE | 🟢 | Deux fenêtres (Qt + ancienne) ouvertes en même temps : Thumb Cam lit la Qt | Voulu : la fenêtre Toolbox gagne ; fermer l'une ou l'autre |

### Idées de micro-gains
- Thumb Cam : glisser une HDRI sur la fenêtre ; préréglages sauvegardés (même système que Wetness).
- Texture Builder : double-clic sur une ligne = sélectionner les objets qui recevront ce shader.
- Material Unifier : Entrée dans le filtre = cocher toutes les lignes visibles.
- Organizer : raccourci clavier A = AUTO quand la fenêtre a le focus.

## Itération 0.22.0 - 2026-12-07 : Render Passes lit et modifie TES render layers

Demande de Jérémie (captures de son Render Setup : Render_FG / MG / BG, FogCard, Searchlight, Volume, ClayOverride,
collections par expressions, sous-collections shapes, aiMatte / castsShadows / visibility / aiExposure) :
« est-ce que c'est capable de lire nickel mes render layers ? Quand j'ai ouvert l'interface, rien ne s'affichait.
Shadow catcher, clay en preset ; le plus fluide possible ; les sets, je dois pouvoir les supprimer et les ajouter
rapidement ; les deux sont corrélés : c'est juste une interface custom où c'est plus simple pour moi de les faire ;
un vrai rework UI / UX, mieux que Render Setup, avec des couleurs ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Lecture des layers faits main : snapshot Maya (API vérifiée sur le devkit 2022) puis lecture pure testée | ✅ 🧪 |
| OUT | Édition dans les deux sens : collections JTB_ à la fin du layer, jamais tes collections | ✅ 🧪 |
| OUT | État Clay + préréglages Clay et Shadow catcher ; + Layer, supprimer un layer | ✅ 🧪 |
| OUT | Sets Maya comme lignes ; Quick Sets : Alt+clic ajoute, molette supprime, adopter ses sets | ✅ 🧪 |
| UI | ◇ tes layers (pointillés) / ● passes toolbox ; ✎ changements ; point orange = override en plus | ✅ |
| UI | Carte « ce que contient le layer » en clair ; filtre de lignes ; lignes regroupées (×8) | ✅ |
| UI | Clic de case sans refaire le tableau ; pastilles fantômes supprimées | ✅ |
| CODE | 25 tests (lecture du Render Setup type de Jérémie, éditions, réouverture, clay, sets) | ✅ |
| DOC | Fiche réécrite, TESTS §27 | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Écrire dans les layers de l'artiste | Jamais ses collections : seulement JTB_ à la fin ; question avant d'écrire ; un Ctrl+Z ; « Oublier mes changements » |
| OUT | 🟠 | API Render Setup non officielle (Autodesk) : une méthode absente d'une version | Chaînes de repli (names / getAbsoluteNames / staticSelection) ; soucis listés « ⋯ > diagnostic » |
| OUT | 🟠 | Une sous-collection shapes qui ne vise qu'une partie d'un groupe : toute la ligne affichée matte | Le détail des membres est au survol ; à affiner avec un diagnostic réel |
| OUT | 🟠 | Revenir à « comme la scène » pour l'atmosphère d'un layer qui avait son override | L'override existant n'est pas retiré (on ne touche pas au sien) : le changer dans Render Setup |
| OUT | 🟢 | Clic molette accidentel sur un set | Le set seul est supprimé (jamais le contenu) et Ctrl+Z le ramène ; message dans la barre |

### Idées de micro-gains
- Glisser une case sur d'autres cases pour copier son état (peinture).
- Couleur des layers reprise de Render Setup (Maya 2022+ a une couleur de layer) au lieu de la palette.
- Ligne « tout le reste » qui montre ce qui n'est dans aucune ligne du tableau.

## Itération 0.21.2 - 2026-12-07 : licence MIT

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| INST | Fichier LICENSE (MIT), section Licence du README, lien avec THIRD_PARTY.md | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| INST | 🟢 | Le titulaire est le pseudo GitHub (jeremthings) | Jérémie peut y mettre son nom complet quand il veut |
| INST | 🟢 | Code tiers futur sous licence incompatible (GPL) | Règle existante : rien sans licence compatible, listé dans THIRD_PARTY.md |

## Itération 0.21.1 - 2026-12-07 : tailles de fenêtre

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Quick Sets 420×400 et Model Check 560×620 : plus de demi-fenêtre vide à l'ouverture (audit C4 levé) | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟢 | Avec beaucoup de résultats, Model Check paraît plus court | La liste défile ; la taille choisie est retenue d'une ouverture à l'autre |
| INST | 🟠 | Dépôt public sans fichier LICENSE = tous droits réservés par défaut | Question posée à Jérémie (MIT / tous droits réservés) ; notices tierces déjà dans THIRD_PARTY.md |

## Itération 0.21.0 - 2026-12-07 : tes propres passes + outil Exemples

Demande de Jérémie : « est-ce qu'on peut loader les exemples de workflow depuis le tool ? [...] les passes
que tu crées sont fictives ; moi j'ai mes dossiers, je fais ma popote, je ne veux pas être rigged par des
render passes déjà écrites, je veux créer les miennes, mais plus facilement ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Render Passes : créer SA pass (nom + départ), nom deviné depuis la sélection | ✅ 🧪 |
| OUT | Sélection d'un enfant = son groupe du tableau ; éléments inconnus ajoutés automatiquement | ✅ 🧪 |
| OUT | Générateurs : une pass par lumière, une pass par élément ; « X seul » au clic droit | ✅ 🧪 |
| OUT | Outil Exemples : 4 démarches, scènes construites ou ouvertes, proposition d'enregistrer avant | ✅ 🧪 |
| UI | Préréglages rangés dans « Modèles » (facultatifs) ; ligne de création toujours visible ; tableau vide guidé en 2 étapes | ✅ |
| UI | Cartes d'exemple : niveau coloré, démarche dépliable, Ouvrir la scène / Ouvrir l'outil | ✅ |
| CODE | 11 tests : sélection, nom deviné, départs, copie, générateurs, cohérence des exemples (outils, fichiers) | ✅ |
| DOC | TESTS §26, fiche Render Passes réécrite, fiche Exemples | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Ouvrir un exemple ferme la scène en cours | Question Enregistrer / Ne pas enregistrer / Annuler avant tout |
| OUT | 🟠 | Deux passes au même nom (nom deviné identique) | Le nom reçoit un suffixe s'il existe (unique_name) ; alerte « même nom de layer » en plus |
| OUT | 🟠 | « Une pass par élément » sur une grosse scène crée des dizaines de passes | Générer agit sur les éléments du TABLEAU (tes groupes), pas sur chaque mesh ; Ctrl+Z annule |
| OUT | 🟢 | Le nom deviné garde un suffixe inutile (seuls `_grp`, `_geo`, `_lgt`... sont retirés) | Le champ est éditable avant de créer |

### Idées de micro-gains
- Render Passes : glisser une ligne sur une pastille de pass = la passer en Visible dans cette pass.
- Render Passes : retenir le dernier départ choisi.
- Exemples : un exemple « Set dress d'une rue » (Scatter + Organizer) quand Jérémie l'aura validé.

## Itération 0.20.0 - 2026-12-07 : Render Passes, tous les cas Arnold + scène d'exemple

Demande de Jérémie : « dans les render layers on peut override l'atmosphérique, choisir les AOV pour chaque
pass ; pour les StandIns on doit override aussi pour les mettre en matte ; il faut pouvoir tester tous ces
cas pour qu'Arnold fonctionne nickel. Pousse plus loin les cas simples, standards et complexes, et fais une
scène .ma dans un dossier exemple. »

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Atmosphère / motion blur par pass (ignoreAtmosphere / ignoreMotionBlur en override de layer) | ✅ 🧪 |
| OUT | AOV par pass (collection AOV du layer, repli sur un override d'enabled), AOV absents créés | ✅ 🧪 |
| OUT | StandIn : overrideMatte avec aiMatte, overrideShaders avec l'attrape-ombres | ✅ 🧪 |
| OUT | État Attrape-ombres (shader override aiShadowMatte partagé) | ✅ 🧪 |
| OUT | 9 préréglages en 3 niveaux, Lumière solo (la sélection de lumières seule allumée) | ✅ 🧪 |
| OUT | Alertes Arnold : moteur, caméras, .ass introuvable, atmosphère, attributs MtoA, AOV | ✅ 🧪 |
| OUT | Rendre la pass ; scène exemple construite dans Maya (⋯) | ✅ 🧪 |
| UI | Barre « réglages Arnold de la pass en focus », dialogue AOV à groupes rapides, repères sur les pastilles, cases réduites au symbole si étroites, tableau sans ascenseur | ✅ |
| CODE | 12 nouveaux tests (exemple sans alerte, StandIn, ombres, utilitaires, pièges Arnold), lint du .ma | ✅ |
| DOC | exemple/render_passes/LISEZMOI.md (9 cas, pièges), TESTS §25, fiche outil | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| INST | 🟠 | Le .ma est écrit sans Maya : un nom d'attribut MtoA mal deviné fait échouer une ligne à l'ouverture | Noms longs uniquement, lint dans check.py ; parade ⋯ > Créer la scène exemple (construite par Maya) ; TESTS 25.1 |
| OUT | 🟠 | Script node du chemin StandIn bloqué par la sécurité de Maya | Le chemin relatif marche si le projet Maya est le dossier exemple ; l'alerte « .ass introuvable » le dit |
| OUT | 🟠 | AOV par layer : l'API `AOVChildCollection` peut différer selon la version | Repli sur un override d'`enabled` dans les réglages de rendu ; souci listé dans le Script Editor |
| OUT | 🟢 | crypto_object / crypto_material créés par `AOVInterface.addAOV` sans shader cryptomatte selon la version de MtoA | TESTS 25.8 ; à défaut, ajouter les AOV crypto dans Render Settings une fois |

### Idées de micro-gains
- Render Passes : « Rendre toutes les passes » (batch local), avec une vignette par pass dans le tableau.
- Render Passes : préréglage « Une pass par lumière » (Lumière solo répété automatiquement).

## Itération 0.19.0 - 2026-12-07 : coins harpés, problèmes de scène, Render Passes 🧪

Demandes de Jérémie :
- « fais le harpage des coins du Brick Wall et les problèmes de scène, fixe les préventions, continue
  d'itérer sur l'UI/UX » ;
- « une interface plus easy pour les render layers, en expérimental, un peu comme les passes de Karma ;
  neat, des couleurs, de la fluidité ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Brick Wall : harpage automatique des coins (faces, blocs, pignon, 5 appareils), rangs alignés entre murs reliés | ✅ 🧪 |
| OUT | Brick Wall : groupe = un mur par objet ; mur freezé tourné = orientation retrouvée (boîte orientée) ; faces coplanaires réunies ; shape acceptée | ✅ 🧪 |
| OUT | Brick Wall : avertissements (faces trop étroites, faces réunies, source disparue) | ✅ 🧪 |
| OUT | Render Passes : tableau éléments × passes, 4 états, préréglages, alertes, application en layers rp_ | ✅ 🧪 |
| UI | Render Passes : cases en pastilles colorées dessinées à la main, colonne en focus, survol, pastilles de pass, légende cliquable, touches 1 à 4 | ✅ |
| CODE | Tests check.py : 0 croisement aux coins (5 appareils + L de blocs), coplanaires, mur freezé, 12 tests du modèle de passes | ✅ |
| CODE | Ancien tableau de risques relu : MLdeleteUnused, instances, noms en double, Recharger, unités Wetness étaient déjà corrigés | ✅ |
| DOC | TESTS §24, HOUDINI_BRIQUES (coins), fiche Render Passes | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Render Passes : l'API renderSetup varie selon la version de Maya (`staticSelection`, `createAbsoluteOverride`) | Chaque override dans un try, souci listé dans le Script Editor ; repli sur un motif de noms ; Ctrl+Z ; 🧪 |
| OUT | 🟠 | Réappliquer supprime les layers rp_ : un réglage fait à la main DANS un layer rp_ (AOV, override ajouté) est perdu | Seuls les layers créés par l'outil sont remplacés (liste `applied`). Règle à dire : régler dans le tableau, pas dans Render Setup |
| OUT | 🟠 | Un élément renommé dans l'Outliner n'est plus retrouvé (nom long gardé) | Alerte rouge « Introuvable » ; retirer la ligne et la rajouter. Backlog : suivre l'UUID |
| OUT | 🟠 | Brick Wall : deux murs pleins de hauteurs différentes ne sont pas harpés | Voulu : les rangs ne peuvent pas s'aligner. Les coins restent libres, comme avant |
| OUT | 🟢 | Brick Wall : boîte orientée seulement autour de Y (un mur penché freezé reste mal orienté) | Prendre ses faces : chaque face donne son propre plan |

### Idées de micro-gains
- Render Passes : glisser une ligne d'élément d'une pass à l'autre, ou un clic droit « solo » (visible ici, matte ailleurs).
- Render Passes : bouton « Rendre la pass » qui ouvre l'Arnold RenderView directement sur le bon layer.
- Brick Wall : afficher le nombre de coins harpés en direct avant de construire.

## Itération 0.18.2 - 2026-12-07 : ré-audit complet, Brick Wall sans crash

Demandes de Jérémie : « c'est un bouton dans Maya que je clique, ça fait les briques et ça ajuste sans
crash ? » puis « ré-audite toute la Jerem Toolbox à la recherche de bugs UI/UX ou de bugs ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Brick Wall : Ctrl+Z retire tout le mur (mesh API créé sous un transform cmds) | ✅ 🧪 |
| OUT | Brick Wall faces : objet visible (mortier), briques 4 mm devant, nouveau tirage OK | ✅ 🧪 |
| OUT | Brick Wall : confirmation au-delà de 150 000 briques (4 000 instances), erreurs attrapées | ✅ 🧪 |
| OUT | « Ouvrir le dossier » : un seul ouvreur (`workflow.open_path`), jamais d'erreur Python | ✅ 🧪 |
| CODE | Test singe `dev/monkey_ui.py` : 501 clics, 0 bug de code ; branché dans check.py | ✅ |
| CODE | pyflakes : imports morts retirés (scene_setup, export_assets, group_per_asset) | ✅ |
| UI | Audit UI : 33 fenêtres, 0 erreur, 3 avertissements acceptés | ✅ |
| DOC | HOUDINI_BRIQUES, fiche Brick Wall, TESTS §23.12 à 23.14 | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Scène en mm ou objet à la mauvaise échelle : un mur de millions de briques fige Maya | Estimation avant construction et question avec l'unité de la scène |
| CODE | 🟠 | `MFnMesh.create(parent=...)` pas encore vérifié dans Maya 2022 | TESTS 23.2 : Ctrl+Z doit tout retirer. Sinon, revenir au parent cmds |
| OUT | 🟢 | Mode faces : les briques débordent un peu de la face (4 mm) | Voulu : pas de z-fighting avec la face. Réglable via `face_out` |
| CODE | 🟢 | Le test singe tourne sur une fausse scène : il ne voit pas les bugs qui dépendent des vraies données | Les erreurs « maya » sont listées à part ; les tests Maya de Jérémie restent nécessaires |

### Idées de micro-gains
- Brick Wall : afficher l'estimation du nombre de briques en direct sous le gros bouton, avant de cliquer.
- « Ouvrir le dossier » : si le dossier n'existe plus, proposer d'ouvrir le parent le plus proche.

## Itération 0.18.1 - 2026-12-07 : Save +1 toutes conventions

Question de Jérémie : « est-ce que le Save +1 reconnaît 0001, v0001, 001 ? » Réponse : non, seulement
`_vNNN` en fin de nom. C'est corrigé.

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Save +1 : `vNNN` n'importe où (la dernière), chiffres seuls en fin de nom, nombre de chiffres gardé, séparateurs `_ . -`, casse du V gardée | ✅ 🧪 |
| CODE | 12 cas testés dans check.py (dont v999 -> v1000, `level2` qui n'est PAS une version) | ✅ |
| DOC | Journal des améliorations en page lisible (mode nuit, frise des itérations) | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Un nom finissant par des chiffres qui ne sont pas une version (`rue_2048`) est incrémenté (`rue_2049`) | Seulement s'il y a un séparateur avant (`level2` intact). Le nom sauvé est affiché. Ctrl+Z n'existe pas pour un fichier : l'ancien reste sur le disque, rien n'est écrasé |

### Idées de micro-gains
- Save +1 : afficher « v003 -> v004 » dans le message, et un clic sur le message ouvre le dossier.

## Itération 0.18.0 - 2026-12-07 : audit UI automatique, étagère, Brick Wall

Demandes de Jérémie :
- « tu as bien vérifié les paddings, les boutons… ré-analyse tout » ;
- « balance des audits à la chaîne, plein de types de vérif » ;
- « ajoute des boutons à la shelf, ou décompose des tools ? » ;
- « un script mur de briques, très réaliste, layout dans Maya puis Houdini ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| CODE | `dev/audit_ui.py`, branché sur check.py : environ 20 vérifications. **G** géométrie (champ écrasé, débordement, cible de clic, taille). **T** textes (bouton ou libellé coupé, en-tête coupé, anglais, majuscules, liste étroite). **C** cohérence (1 gros bouton, doublons, marges, vide). **K** clavier (Entrée, Échap). **A** contraste. **R** registre. **S** étagère. Le tout sur chaque onglet et sur la fenêtre principale à 640 et 420 px. Chaque détecteur a été testé sur une fenêtre volontairement cassée | ✅ |
| UI | Entrée dans un champ ne déclenche plus le premier bouton de la fenêtre (c'était « ? » : l'aide s'ouvrait) | ✅ 🧪 |
| UI | `ToolDialog.fit_height()` : plus de champs écrasés (5 fenêtres) | ✅ 🧪 |
| UI | Fenêtre principale < 560 px : barre latérale en icônes, barre d'actions en icônes, accueil sur 1 colonne | ✅ 🧪 |
| UI | Cartes : description entière, nom en « … » si la place manque, pastilles jamais étirées, boutons ☆ ? en 24 px | ✅ 🧪 |
| OUT | **Brick Wall** (5 appareils, 6 formats, objets ou faces, usure, mortier, sculptées, Houdini) | ✅ 🧪 |
| INST | Étagère de 7 boutons (`core/shelf_defaults.py`, lu par l'installeur) + « Remettre les boutons d'étagère » | ✅ 🧪 |
| DOC | `docs/HOUDINI_BRIQUES.md` ; aperçu interactif publié en page privée claude.ai | ✅ |

### Étagère : boutons en plus ou outils décomposés ? (décision)
- **Pas de décomposition.**
  - Couper Assign+ ou Scene Doctor en petits boutons multiplie les portes et fait perdre le contexte
    (aperçu, options, résultat).
  - La v0.16 a justement réuni 3 outils de shader en un seul.
- **Gestes d'un clic** (Freeze, Pivot bas, Combiner...) : ils restent dans la barre d'épingles de la
  toolbox, qui est personnalisable, fonctionne en dock et se range.
- **Étagère** : elle sert quand la toolbox est fermée. Elle porte donc les 2 portes d'entrée et les 5
  outils quotidiens d'un artiste d'environnement.
- **Tout le reste** : clic droit sur une carte > « Ajouter à l'étagère ».

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Brick Wall : coin de deux murs, les briques se croisent dans l'angle | Écrit dans l'aide et la doc. Harpage au backlog (P2) |
| OUT | 🟠 | Brick Wall : `MFnMesh.create` / color set peuvent différer selon la version de Maya | Color set dans try : jamais bloquant. Statut 🧪 |
| OUT | 🟢 | Brick Wall : des milliers d'instances sculptées alourdissent la scène | Blocs par défaut (un mesh). La doc pousse à faire les variantes dans Houdini |
| UI | 🟠 | L'audit tourne hors Maya (PySide6, police différente) : une coupure de 2 px peut passer | Tolérances de 2 à 3 px. Les vrais retours viendront des tests dans Maya |
| UI | 🟢 | `fit_height` agrandit une fenêtre au-delà de l'écran | Plafonné à la hauteur d'écran disponible moins 60 px |
| INST | 🟢 | La mise à jour par « Recharger » ne pose pas les nouveaux boutons d'étagère | Paramètres > Interface > Remettre les boutons d'étagère, ou re-glisser l'installeur |

### Idées de micro-gains
- ✅ Wetness : « ↺ 0.8 » au lieu de « 0.8 », on voit que c'est un retour à la valeur conseillée.
- ✅ Brick Wall : mur sélectionné + 🎲 = nouveau tirage immédiat, avec les mêmes réglages relus sur le mur.
- ✅ Brick Wall : changer une dimension passe le format sur « Sur mesure », tout seul.
- Brick Wall : coller le chemin du .json exporté dans le presse-papier, pour Houdini.
- Brick Wall : bouton « Sélectionner les briques abîmées » (faces du mesh par color set).

## Itération 0.17.0 - 2026-12-07 : phase 4 (la toolbox apprend de l'usage) + aperçu interactif

Demandes de Jérémie : « go fais la phase 4 et micro gains aussi, on charbonne l'UX » ; « ça va pas peser
des giga ? » (non : ~4 Ko) ; « l'interface est possible à avoir en interactif avec les hovers ? ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Compteur d'usage local `core/usage.py` (une ligne par outil, outils disparus purgés, jamais bloquant) | ✅ 🧪 |
| UI | « Rarement utilisés (n) ▸ » replié en bas des catégories : 30 jours sans ouverture, jamais favoris / épingles, rien le 1er mois | ✅ 🧪 |
| UI | Accueil « À ÉPINGLER ? » : 3 outils ouverts 5 fois ou plus, [📌 Épingler] [✕ ne plus proposer] | ✅ 🧪 |
| UI | Recherche métier (`registry.JARGON`, 33 outils) + classement nom puis usage ; Entrée = 1er affiché | ✅ |
| UI | « ⋯• » orange + infobulle quand une option diffère de l'habitude (`ToolDialog.add_option`) | ✅ 🧪 |
| UI | TX Converter propose sourceimages ; Export par Asset retient tri / filtre | ✅ 🧪 |
| DOC | Aperçu interactif `docs/apercu_interface.html` (généré, hors ligne, vraies captures de 32 fenêtres) | ✅ |
| CODE | `dev/capture_windows.py`, `dev/gen_ui_mock.py` (appelé par gen_docs) ; tests usage / recherche dans check.py | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟠 | Un outil saisonnier (Wetness) se range alors qu'on le cherche | Recherche le trouve toujours ; un clic déplie ; option « ne jamais ranger » ; favori = jamais rangé |
| CODE | 🟢 | usage.json illisible (copie, disque plein) | Lecture tolérante (repart à zéro), écriture jamais bloquante |
| UI | 🟢 | Suggestions envahissantes | 3 au plus, seuil 5 ouvertures, ✕ définitif |
| DOC | 🟢 | Aperçu interactif en retard sur la toolbox | Régénéré par gen_docs à chaque version ; captures via capture_windows.py |
| UI | 🟢 | Barre d'actions : 9-10 épingles débordaient sur un dock étroit (vu dans l'aperçu) | Fait : icônes seules au-delà de 8 épingles, libellé en infobulle |

### Idées de micro-gains
- ✅ Barre : au-delà de 8 épingles, icônes seules (libellé en infobulle).
- Recherche : afficher « ouvert n fois » sur les cartes des résultats.
- Aperçu interactif : page « Quoi de neuf » qui met en avant les nouveautés de la version.

---

## Itération 0.16.0 - 2026-12-07 : phase 3, un gabarit unique pour les fenêtres

Demande de Jérémie : « go fais la phase 3 complète » (ROADMAP_UX), puis la liste des micro-gains de la 0.14.

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| UI | En-tête : la QUESTION de l'outil sous son nom (40 questions, `registry.QUESTIONS`), bouton « ⋯ » caché tant qu'il est vide | ✅ 🧪 |
| UI | Actions rares rangées dans « ⋯ » : Model Check (profils, rapport), Checklists / Path Mapper / Enchaînements (import / export JSON), Assign+ (options, réparations) | ✅ 🧪 |
| UI | Assign+ = porte unique : onglets Sélection / Par nom - UDIM / Bibliothèque, construits au 1er clic, dernier onglet retenu ; plus de carte Smart Assign / Shader Library dans Shading (toujours cherchables) | ✅ 🧪 |
| UI | 8 fenêtres cmds passées en Qt au gabarit : Color Tags, Asset Layout, Roughness Gamma, Shader Split Preview, Group per Asset, Light Scatter, TX Converter, Export par Asset | ✅ 🧪 |
| UI | Light Scatter : 30 réglages -> 8 visibles + « Plus de réglages » replié, tout mémorisé | ✅ 🧪 |
| UI | Fenêtres Maya restantes : l'en-tête habillé affiche aussi la question | ✅ 🧪 |
| OUT | Group per Asset : tout le passage = UN Ctrl+Z (avant : un par groupe, sans chunk) | ✅ 🧪 |
| OUT | Roughness Gamma : le curseur s'applique au relâché (un geste = un Ctrl+Z, avant : un par pas) | ✅ 🧪 |
| OUT | Combiner : option Paramètres > Gestes rapides « pivot du 1er sélectionné » | ✅ 🧪 |
| UI | Clic molette sur une carte = épingler / retirer de la barre | ✅ 🧪 |
| UI | Model Check : le message après [Corriger] dit que le contrôle a été relancé (il l'était déjà) | ✅ |
| CODE | `ToolDialog(embedded=True)` : une fenêtre devient un onglet d'une autre, sans en-tête | ✅ |
| CODE | Chaque outil porté garde son moteur et son ANCIENNE fenêtre (`launch_cmds()` / `show_ui()` / `main()`) : retour arrière d'une ligne dans le registre | ✅ |
| CODE | check.py : chaque outil a une question en « ? » ; les 3 onglets d'Assign+ se construisent ; les fenêtres portées se construisent hors Maya | ✅ |
| DOC | DESIGN (anatomie : question, ⋯, embedded), ROADMAP_UX (phase 3 ✅ + où sont partis les boutons), TESTS §21 | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟠 | Jérémie cherche un bouton parti dans « ⋯ » | ROADMAP_UX §4 ter liste chaque déplacement ; « ⋯ » est toujours au même endroit, à gauche de « ? » |
| OUT | 🟠 | Un port Qt oublie un comportement de l'ancienne fenêtre (jamais testé dans Maya) | Moteurs inchangés ; ancienne fenêtre appelable ; TESTS §21 ; statut 🧪 |
| OUT | 🟢 | Shader Split Preview colore toujours dès l'ouverture (comme avant) | Choix assumé : c'est le geste attendu ; Restaurer en un clic |
| UI | 🟢 | Assign+ plus large (640 px) pour accueillir la Bibliothèque | Redimensionnable ; dock non concerné |
| CODE | 🟢 | Fenêtres intégrées dans Assign+ : leurs propres réglages « ⋯ » éventuels ne s'affichent pas (pas d'en-tête) | Aucune des deux n'en a aujourd'hui ; à faire suivre vers l'hôte si besoin |
| OUT | 🟠 | 4 gros outils restent en fenêtre Maya (Organizer, Thumb Cam, Texture Builder, Material Unifier) | Volontaire : 1 400 à 3 200 lignes chacun, trop risqué sans Maya ; un par un après retours |

### Idées de micro-gains
- Assign+ : glisser-déposer un shader de l'Hypershade sur l'onglet Sélection.
- Export par Asset : mémoriser le tri et le filtre.
- TX Converter : proposer d'office le dossier des textures de la scène ouverte.
- « ⋯ » marqué d'un point quand une option diffère du défaut (ROADMAP §4).

### Tri de scripts reçus (5)
Rename Shader, Transfer Vertex Position, Unit Converter, Ziva Mirror, Color Changer (licence non
précisée : idées seulement). Aucun retenu : Unit Converter écrit la conversion dans le scale (faux),
Ziva = plugin créature, Color Changer = clés de couleur aléatoires (hors env). Rename Shader et
Transfer Vertex Position : idées valables mais déjà couvertes (Renamer + nomenclature / Transfer
Attributes de Maya) ; en attente d'un « j'en ai besoin » de Jérémie.

---

## Itération 0.15.1 - 2026-12-07 : lisibilité (contrastes AA, icônes à 16 px)

Question de Jérémie : « possible d'améliorer l'interface ou les icônes avec ces skills ? » (skills
« palette de couleurs » et « favicon »). La plupart de ces skills visent le web (Tailwind, .ico,
manifest, iOS), ce qui ne s'applique pas à Qt dans Maya. Deux méthodes en ont été reprises.

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Audit WCAG des couleurs de texte : text_faint à 2.5-3.3:1, gros bouton à 2.3:1, rouge à 3.5:1 -> tous à 4.5:1 ou plus, sans changer l'ambiance (même teintes, plus claires) | ✅ (mesuré) |
| UI | Icônes vues à leur vraie taille (16 et 22 px) : 3 trop chargées, simplifiées (Santé, X-Ray, Origine) | ✅ |
| CODE | `style.contrast()` + test check.py : une couleur de texte sous 4.5:1 casse la vérification | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟢 | Hiérarchie moins marquée entre texte atténué et discret | Écart gardé (#BDBDBD / #A0A0A0) + tailles et graisses différentes |
| UI | 🟢 | Couleurs écrites en dur dans un outil (hors `style.C`) qui échappent au test | Passe faite sur l'UI principale ; reste : outils cmds intégrés (backlog) |

### Idées de micro-gains
- Une rampe de teintes par catégorie (fond de carte légèrement teinté) pour se repérer en un regard.

---

## Itération 0.15.0 - 2026-12-07 : phases 1 et 2 de la feuille de route UX

Demande : « fais la phase 1 et 2 de la roadmap, bien par rapport à mon workflow ; ne touche rien au
studio, tout en local ; rien de dingue », puis « l'UI UX est au cœur de ce tool ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Une seule barre d'actions : 7 épingles par défaut (Save +1, Snapshot, History, Freeze, Pivot bas, Grouper, Isoler) + Maya ▾ / Vue ▾ / Plus ▾ ; plus de 30 boutons visibles avant -> 10 | 🧪 |
| UI | Épingler / retirer / déplacer : sous-menu « Épingler dans la barre » de chaque menu, clic droit sur un bouton ou une carte ; Réinitialiser la barre | 🧪 |
| UI | Accueil : Favoris + Récents (8) en cartes compactes, tuiles de catégories ; ouverture toujours sur Accueil | 🧪 |
| UI | Barre latérale : 9 entrées -> 7 (Labo en bas de Pipeline ; Favoris + Récents fusionnés dans Accueil) | 🧪 |
| UI | SETS : bandeau caché tant qu'il n'y a pas de set (Plus ▾ > Nouveau set depuis la sélection) | 🧪 |
| UI | Pastille Santé dans l'en-tête (verte / orange / rouge, infobulle = détail) | 🧪 |
| OUT | Fenêtre Santé : 8 contrôles rapides de Scene Doctor, cartes Voir / Corriger / → outil, Corriger le sûr, 3 portes (Scene Doctor, Model Check, Checklists) | 🧪 |
| CODE | `ui/pins.py` (pur), `tools/scene/health.py` (scan à budget de temps, contrôle qui casse = ignoré), cartes / verdict partagés dans `ui/widgets.py` | ✅ |
| CODE | Tests purs : épingles (doublons, barre pleine, déplacer, ids), scan Santé (tri, budget, erreurs), pastille, alias de catégories | ✅ |
| INST | Tout en local : préférences Maya du poste (optionVar), aucun fichier ni réseau ; anciens ids de catégorie (2e icône d'étagère, Labo) redirigés | ✅ |
| DOC | README, ROADMAP_UX (résultat v0.15), TESTS § 20, captures | ✅ |
| UI | Passe « lisibilité » demandée par Jérémie : marges sur une échelle 4 / 8 / 12 / 14 px (fenêtres, cartes, barre, aide), « … » sur les textes coupés, recherche plus courte | 🧪 |
| UI | Icônes revues : History barré, pivots sur un cube, Maya ▾ = fenêtres, Vue ▾ = viewport, Dossier en tuile (bug d'écrasement de l'icône par une action qui la partage) | 🧪 |
| UI | Barre de chargement fine dans toutes les fenêtres d'outils (`ToolDialog.loading`) : Santé, Model Check (par mesh), Scene Doctor (par contrôle), avec le nom de ce qui tourne | 🧪 |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| UI | 🟠 | Jérémie cherche un bouton qui a quitté la barre (Doctor, Piv. centre, Origine, Noms, fenêtres MAYA, VUE) | Tout est dans Maya ▾ / Vue ▾ / Plus ▾, avec un 📌 sur ceux qui sont épinglés ; la recherche trouve tout ; un clic pour épingler |
| UI | 🟠 | Une fenêtre Maya ou une bascule de vue utilisée sans arrêt coûte maintenant 2 clics | Épingler dans la barre (au plus 10) |
| OUT | 🟠 | Pastille lente sur une très grosse scène (textures sur un lecteur réseau) | Plafond d'une seconde en automatique ; le reste est « non vérifié » ; réglage pour la couper |
| OUT | 🟢 | scriptJobs de la pastille laissés derrière après fermeture | Tués à la fermeture de la toolbox et avant d'en recréer |
| OUT | 🟢 | Pastille fausse après une modification sans sauvegarde | Elle se recalcule à la sauvegarde ; un clic sur la pastille re-vérifie tout de suite |
| UI | 🟢 | Un ancien favori ou un ancien Récent pointe vers un outil disparu | Ignoré à l'affichage (filtré par le registry) |

### Idées de micro-gains
- Glisser un bouton de la barre pour le déplacer (aujourd'hui : clic droit > Déplacer).
- Pastille Santé : clic milieu = re-vérifier sans ouvrir la fenêtre.
- Accueil : un 3e bloc « Suggérés » d'après la scène (ex. textures manquantes -> Path Mapper).

---

## Itération 0.14.0 - 2026-12-07 : sanity check, doc hors ligne, Combiner, feuille de route UX

Demandes : « un model sanity check nickel chrome », « un truc vraiment neat en design », « trop de
boutons, je devrais savoir direct où regarder », « pas d'internet au studio, pas d'ouverture de
Chrome », puis « ajoute ce script » (Smart Combine) et « tiens à jour le tableau des améliorations ».

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Model Check : groupe **Scène** (11 contrôles : nodes inconnus, contraintes, animation, expressions, plusieurs shapes, shapes orphelines, objets cachés, normales verrouillées, lumières, caméras, render layers), 39 contrôles au total | 🧪 |
| OUT | Profil **Sanity check complet** par défaut (tout sauf le chevauchement d'UV, lent) | 🧪 |
| OUT | **Corriger le sûr** : nodes inconnus, shapes orphelines, noms de shapes, groupes vides, en un Ctrl+Z | 🧪 |
| UI | Model Check redessiné : verdict coloré, 3 compteurs, une carte par problème (Voir / Corriger / → outil), OK masqués, réglages dans « ⋯ » | 🧪 |
| OUT | **Combiner** (action rapide + étape d'enchaînement) : nom du 1er sélectionné, rangé sous son parent, sans groupe ni transform vide, historique supprimé, pivot recentré | 🧪 |
| UI | Documentation **dans Maya** : lecteur intégré (TOOLS, TESTS, INSTALL, ROADMAP_UX), recherche dans la page, liens externes bloqués | 🧪 |
| CODE | Garde-fou `check.py` : aucun `webbrowser`, `QDesktopServices`, `openUrl`, `urllib`, `requests` dans la toolbox | ✅ |
| CODE | Tests purs : profil sanity, `safe_fixable`, `combine_plan` | ✅ |
| DOC | `docs/ROADMAP_UX.md` : diagnostic des boutons, charte en 7 principes, phases 1 à 4 | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Combiner : shaders par face perdus si les objets ont des SG instanciés différemment | polyUnite garde les assignations par face ; à vérifier au 1er test |
| OUT | 🟠 | Combiner sous un groupe vidé par le combine : parent supprimé | Le parent est vérifié (`objExists`) ; sinon le mesh reste à la racine |
| OUT | 🟢 | Combiner d'objets référencés | Refusé avec un message clair |
| OUT | 🟠 | Contrôle « normales verrouillées » lent sur un très gros mesh | API OpenMaya (pas de boucle cmds) ; désactivable dans « ⋯ » |
| OUT | 🔴 | « Corriger le sûr » supprime un node inconnu encore utile (plugin absent sur CE poste seulement) | Gravité « erreur » expliquée sur la carte ; un seul Ctrl+Z ; Snapshot conseillé |
| UI | 🟢 | Le lecteur de doc n'affiche pas les GIF animés | Les fiches restent lisibles ; images fixes OK |
| INST | 🟢 | Une future « vérification de mise à jour » par GitHub violerait la règle hors ligne | Backlog réécrit : comparaison avec le dossier réseau du studio |

### Idées de micro-gains
- ✅ v0.16 Model Check se relance tout seul après un [Corriger] (c'était déjà le cas ; message clarifié).
- ✅ (déjà là) Recherche : Entrée = lancer le premier résultat.
- ✅ v0.16 Clic milieu sur une carte = l'épingler dans la barre.
- ✅ v0.16 Combiner : option « garder le pivot du 1er » (Paramètres > Gestes rapides).

---

## Itération 0.13.3 - 2026-12-02 : la pluie suit l'orientation du bâtiment

Retour : « le toit du fond va de gauche à droite au lieu de haut en bas, même en world » puis
« donc si un bâtiment est rotate à 90 ça casse ? » -> oui pour les étirements X (axe du monde).

- **OUT** : mode Objet = `(P - ancre)` tourné autour de Y par l'orientation de l'asset
  (`yaw_cs` depuis sa matrice monde, user data `jtbCos` / `jtbSin` par shape, noeuds
  `JTB_Wet_rotA/rotB/rotX/rotZ/rotPos`). Y reste la hauteur du monde.
- **CODE** : tests purs (90°, asset couché, matrice dégénérée) + scène simulée (le bruit lit rotPos).

### Problèmes potentiels repérés
| Risque | Prévention |
|---|---|
| Bâtiment tourné après coup : orientation périmée | Recalcul à chaque Mouiller / aperçu / repère ; [Coulures : recalculer] ; infobulle |
| Calques texture en triplanaire : ne tournent pas (aiTriplanar sans entrée de position) | Noté ; piste : projection « gravité » maison si besoin |
| Toits en pente comptés comme « sol » (flaques sur les toits) | À confirmer avec l'aperçu Flaques ; piste : seuil sol conseillé plus strict (0.85) |

---

## Itération 0.13.2 - 2026-12-02 : repère Objet à l'échelle du monde

Demande : « si on scale en mode objet, ça doit scaler comme en world ; l'effet est cool ; je veux
que la position soit haut bas ».

- **OUT** : mode Objet = `P - ancre` (`JTB_Wet_localPos`, ancre lue par aiUserDataFloat
  `jtbPivotX/Y/Z`), branché sur l'entrée P de tous les aiNoise et sur la hauteur des coulures /
  calques Hauteur ; Monde = P. Plus de Po nulle part.
- **OUT** : l'ancre est posée même sans coulures ; `refresh_leak_sources` la met à jour.
- **CODE** : tests purs (plan, ancre) + bascule Monde <-> Objet sur la scène simulée.

### Problèmes potentiels repérés
| Risque | Prévention |
|---|---|
| Objet déplacé après coup : l'ancre est périmée, le motif glisse | Recalcul à chaque Mouiller / aperçu / repère ; bouton [Coulures : recalculer] ; infobulle |
| Objet ANIMÉ en mode Objet : le motif glisse pendant l'animation | Noté ; piste : recalcul par image (callback) si besoin |
| Entrée `P` absente de aiNoise selon la version de MtoA | Testé par attributeQuery : sans P, le mode Objet se comporte comme Monde |
| Calques texture en triplanaire : restent en monde (pas d'entrée P) | Noté ; le motif des textures est continu dans les deux modes |

---

## Itération 0.13.1 - 2026-12-02 : fatal error en ajoutant une texture

Retour : « ça me fatal error quand je rajoute des calques texture pour la pluie ».

- **OUT** : `plan_layers()` donne un uid stable à chaque calque (neuf si nouveau, copié ou changé
  de mode / type / projection / canal) ; `set_layers` construit seulement ce qui manque, rebranche,
  puis supprime ce qui n'est plus utilisé (déjà débranché). Un nom supprimé n'est jamais réutilisé.
- **OUT** : `_set` compare avant d'écrire (`same_value`, tolère l'arrondi float32).
- **CODE** : scène simulée dans check.py : ajouter (0 suppression), régler (0 création, 0
  rechargement de texture), réordonner, changer de mode (nom neuf), retirer, désactiver. Le même
  scénario lancé sur le code 0.13.0 montre 5 noeuds supprimés puis recréés sous le même nom.

### Problèmes potentiels repérés
| Risque | Prévention |
|---|---|
| Retirer un calque supprime encore des noeuds pendant l'IPR | Débranchés d'abord, noms jamais réutilisés ; si crash : pause IPR (TESTS 18.4) |
| Ctrl+Z après un ajout : l'UI garde l'uid d'un calque annulé | Le plan donne un uid neuf si l'uid n'est plus dans la scène |
| Lecture getAttr avant chaque écriture (un peu plus lent) | Négligeable (quelques dizaines d'attributs par calque) |

### Idées de micro-gains
- Glisser-déposer des images de l'explorateur sur la liste des calques = un calque texture chacune.

---

## Itération 0.13.0 - 2026-12-02 : repère de la pluie et occlusion

Demande : « mixer avec l'ambient occlusion et gérer ses paramètres » et « choisir monde ou objet :
j'ai de la pluie qui va de gauche à droite et de haut en bas, je veux de haut en bas ».

- **OUT** : `set_space()` / `space_plan()` : position P ou Po, `coordSpace` de TOUS les aiNoise et
  aiTriplanar `JTB_Wet_*` (calques compris), sommets des coulures recalculés (`leak_top_world`).
- **OUT** : calque `ao` (aiAmbientOcclusion : farClip, spread, samples), 2 entrées de menu prêtes.
- **UI** : combo « Repère de la pluie » (infobulle : quand choisir quoi) ; réglages AO avec
  valeurs conseillées.
- **CODE** : tests purs (repère, sommet monde en cm, AO sur place, menu).

### Problèmes potentiels repérés
| Risque | Prévention |
|---|---|
| L'AO dans un shader coûte des rayons (temps de rendu) | Échantillons à 3 par défaut, dans « Avancé » ; noté dans l'infobulle et les TESTS |
| `farClip` en unités Arnold (cm) alors que la scène est en mètres | À vérifier en test 17.4 ; sinon multiplier par l'échelle de scène |
| Repère Monde + objet animé = la pluie « glisse » sur l'objet | Infobulle : choisir Objet pour l'animation |
| Scènes mouillées avant 0.13 : pas d'attribut de repère -> Monde | Les coulures sont recalculées au prochain Mouiller / aperçu |

### Idées de micro-gains
- Détection automatique : si un asset a une rotation X de ±90° (Z-up), proposer Monde d'office.
- Bouton « Abri au sec » directement sur la base (sans passer par les calques).

---

## Itération 0.12.3 - 2026-12-02 : masque terne

Retour : « je voyais en 0.11.1… c'est la preview mask le problème ».

- **OUT** : la fonction d'aperçu était identique ; c'est le masque qui avait changé (défauts des
  calques affaiblis en 0.12.1). Retour aux défauts 0.11.1.
- **CODE** : test de non-régression sur les défauts des calques.

### Problèmes potentiels repérés
| Risque | Prévention |
|---|---|
| Changer un défaut change le rendu de tout calque créé ensuite | Règle : ne plus toucher aux défauts sans le noter en « Modifié » et sans test |
| Les calques créés en 0.12.1/0.12.2 gardent leurs valeurs faibles | Bouton conseillé « 1 » sur l'opacité ; ou recréer le calque |

---

## Itération 0.12.2 - 2026-12-02 : aperçu du masque

Retour de Jérémie : « j'arrive plus à voir le masque au rendu ».

- **OUT** : `preview_sgs()` (shaders mouillés via `listHistory` vers l'aval, sélection, SG déjà en
  aperçu) ; `aiSurfaceShader` basculé et restauré ; originaux en JSON (lit encore l'ancien format).
- **UI** : message rouge si rien à montrer ; rappel « Refresh dans l'IPR ».
- **CODE** : test sur un graphe Maya simulé dans check.py (2 SG, dont un en aiSurfaceShader ; retour
  exact aux branchements d'origine).

### Problèmes potentiels repérés
| Risque | Prévention |
|---|---|
| Cause exacte non reproduite hors Maya | Le message du Script Editor dit quoi est basculé ; demander à Jérémie ce qu'il voit |
| Sélection d'un objet non mouillé = il passe aussi en aperçu | Voulu (voir le masque partout) ; « Retour aux shaders » le restaure |
| Brancher le SG pendant l'IPR = changement de structure | Une seule fois par clic ; tester avec la section 16 |

---

## Itération 0.12.1 - 2026-12-02 : pluie stable et allégée

Demande : « la rain me fait des fatal error… lighten le tool… limite-toi à 2-3 paramètres avec des
recommandations… changer la scale de la texture ne doit pas désélectionner ».

- **OUT** : réglages de calque mis à jour sur place (`structure()` compare la structure ; seules les
  valeurs changent -> `setAttr`). Reconstruction sûre : masque rebranché sur la base, puis delete.
- **OUT** : `keep_selection()` autour de toutes les opérations de pluie.
- **UI** : 2-3 réglages par bloc + bouton « valeur conseillée » ; « Réglages avancés » / « Avancé »
  cachent le reste ; panneau du calque dans une zone défilante ; boutons conseillés élargis (52 px).
- **CODE** : tests purs dans check.py (régler = sur place ; réordonner / changer de mode = reconstruction).

### Problèmes potentiels repérés
| Risque | Prévention |
|---|---|
| Arnold peut encore planter si l'on supprime un calque pendant l'IPR (reconstruction) | Débrancher avant delete ; TESTS 16.4 : noter tout crash (conseil : pause IPR) |
| Un réglage avancé caché reste actif (ancien preset) | « Défauts » remet tout ; la case Avancé montre tout |
| Valeur conseillée pas adaptée à l'échelle de la scène | Les réglages en unités (hauteur) passent par l'échelle de scène ; à confirmer en test |

### Idées de micro-gains
- Bouton conseillé = un clic au lieu de chercher la bonne valeur au slider.
- (Idée) « Tout conseillé » : remettre toutes les valeurs visibles aux conseils d'un coup.

---

## Itération 0.12.0 - 2026-12-02 : Quick Sets

| Domaine | Amélioration / risque | Statut / prévention |
|---|---|---|
| OUT | Quick Sets : création en un clic, rappel / ajout / retrait, couleurs, isoler, cacher, renommer | ✅ 🧪 |
| UI | Barre SETS toujours visible, pastilles qui passent à la ligne, retour ✔ immédiat ; fenêtre avec filtre | ✅ |
| UI | Leçons de la capture : fond clair d'un widget perso (WA_StyledBackground), `#RRGGBBAA` lu par Qt comme `#AARRGGBB` (couleurs criardes) -> `rgba()` | ✅ |
| OUT 🟠 | Rafraîchissement par sondage (1,5 s) : un set créé ailleurs apparaît avec un petit délai | Léger (liste de sets) ; P3 : scriptJob |
| OUT 🟢 | Composants d'un mesh dont la topologie change : le set garde des indices | Normal pour Maya ; recréer le set après une modif de topologie |

### Idées de micro-gains
- Quick Sets : raccourcis Alt+1..9 proposés à la création (jerem_toolbox.run_set).
- Quick Sets : glisser une pastille sur une autre = fusionner les deux sets.
- Quick Sets : pastille « dernière sélection » (rappelle ce qui était sélectionné avant).

---

## Itération 0.11.1 - 2026-12-02 : contour (falloff) du blanc

| Domaine | Amélioration / risque | Statut / prévention |
|---|---|---|
| OUT | Flaques : couverture + bord (falloff) propres ; calques : seuil, falloff, forme du contour | ✅ 🧪 |
| UI | Le falloff se règle en « où + quelle largeur » au lieu de « seuil bas / seuil haut » | ✅ |
| OUT 🟢 | Presets d'avant 0.11.1 (sans falloff des flaques) | Valeurs par défaut = l'ancien comportement (0.5 / 0.6) |

---

## Itération 0.11.0 - 2026-12-02 : calques de pluie, ORM, Origine, respirer

### Corrélation
| Demande | Décision |
|---|---|
| Asset pivot en bas + centre du monde dans la barre | Action rapide « Origine » (la Transform Tools « à l'origine » ne posait pas le pivot) |
| Pluie : plus de 3 couches, layers custom add / subtract / multiply | Pile de calques illimitée PAR-DESSUS la base existante (aucune régression) ; sortie stable `JTB_Wet_mask` + migration des shaders déjà mouillés |
| Étirer X / Y, surtout les flaques | Flaques séparées des taches (leur bruit), étirement X / Y partout |
| ORM / ARM / AORM mal assignés | Une définition partagée, 4 outils branchés (Ingest le faisait déjà pour ORM / ARM seulement) |
| Respirer + recherche + titre 0.4.0 | Barre allégée, espacements, Ctrl+F / Entrée ; état du panneau Maya oublié |

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Calques de pluie illimités, 4 types, 4 modes, presets | ✅ 🧪 |
| OUT | Étirement X / Y flaques, taches, calques | ✅ 🧪 |
| OUT | Maps packées dans 4 outils | ✅ 🧪 |
| OUT | Origine (pivot bas + 0,0,0) | ✅ 🧪 |
| UI | Barre aérée, MAYA / VUE espacées, recherche Ctrl+F / Entrée, titre corrigé | ✅ 🧪 |
| CODE | `core/texmaps.py`, `wetness.combine` (calcul des calques en Python, testé) | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Scène mouillée avant 0.11 : les shaders lisaient l'ancien plug | `_ensure_output` rebranche automatiquement sur la sortie stable |
| OUT | 🟠 | Beaucoup de calques texture = beaucoup de textures au rendu | Calques désactivables ; textures en Raw ; conseil .tx |
| OUT | 🟠 | Étirement des taches X / Y = axes du MONDE (un mur orienté en Z ne s'étire pas en X) | Dit dans l'infobulle ; P2 : étirement dans l'espace objet |
| OUT | 🟢 | Occlusion de l'ORM ignorée | Arnold calcule l'occlusion ; dit dans la doc |
| UI | 🟢 | Oublier l'état du panneau perd sa position mémorisée | Taille par défaut 640 x 780, flottant |

### Idées de micro-gains
- Calques de pluie : glisser une image de l'explorateur sur l'onglet = calque texture créé.
- Calque « peinture » : peindre un masque de vertex color comme calque.
- Origine : option « garder Y » (recentrer seulement X / Z).

---

## Itération 0.10.1 - 2026-11-30 : Assign+ coûte que coûte

| Domaine | Amélioration / risque | Statut / prévention |
|---|---|---|
| OUT | Escalade vérifiée en 5 niveaux (mesh, SG, nouveau SG, reconstruction du mesh) | ✅ (simulé) 🧪 |
| OUT | Scene Doctor : SG hors renderPartition (réparation sûre) | ✅ 🧪 |
| CODE | Faux Maya dans `check.py` qui reproduit le warning sans erreur ; prouvé : l'ancien moteur échoue | ✅ |
| OUT 🔴 -> ✅ | Faux succès : Maya avertit sans lever d'erreur | Plus jamais de succès sans `sets -isMember` |
| OUT 🟠 | Reconstruction du mesh : change le noeud (connexions extérieures, contraintes, sets perso perdus) | Seulement si tout le reste a échoué ; pas sur les instances ni les objets avec enfants ; option décochable ; un Ctrl+Z |
| OUT 🟠 | Nouveau SG : les AOV / attributs custom de l'ancien SG ne suivent pas tous | Surface / displacement / volume / aiSurface / aiVolume rebranchés ; dit dans le rapport |
| DOC 🟠 | Leçon : « marche coûte que coûte » = tester les causes côté MESH ET côté SG | Les 4 cas sont dans `check.py` |

---

## Itération 0.10.0 - 2026-11-30 : Assign+ (assignation forcée)

### Corrélation
| Demande | Décision |
|---|---|
| « Connection not made » de temps en temps, il faut forcer | Moteur commun `core/shading.force_assign` : assigner, sinon réparer puis réassigner. Utilisé par Assign+, Smart Assign, UDIM, Shader Library |
| « Une super interface d'assign, mieux que l'Hypershade, textures sélectionnées + mesh » | Outil Assign+ + action rapide sans fenêtre ; textures seules = shader créé ; = greffe P2 « Brancher la sélection » de l'entonnoir (Connect_textures) |
| Prévenir plutôt que guérir | Scene Doctor « Assignations emmêlées » + Tangled_Box dans le Crash Test |

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Assign+ : source / cibles en direct, assignation forcée, rapport ligne par ligne | ✅ 🧪 |
| OUT | Textures -> shader (nom deviné, colorspaces, aiNormalMap) ; shader + textures -> branchées | ✅ 🧪 |
| OUT | Refus expliqués : SG de dôme / light, shader non surface, objet référencé | ✅ 🧪 |
| OUT | Scene Doctor : Assignations emmêlées (réparation garde le par-face) | ✅ 🧪 |
| CODE | `core/shading.py` partagé ; 4 outils passent par lui | ✅ |
| CODE | Tests purs : classification surface / light, composants, nom depuis textures, type de map | ✅ |

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | La réparation coupe AUSSI les assignations par face des autres shaders de l'objet | Seulement si Maya a refusé ; détail dans le rapport ; un Ctrl+Z ; « Démêler » d'abord si on veut garder le par-face |
| OUT | 🟠 | Nom de shader deviné bizarre (textures sans préfixe commun) | Nom modifiable ensuite (Renamer / passe de nomenclature) ; ligne « Nouveau shader » dans le rapport |
| OUT | 🟢 | Plusieurs SG sélectionnés | Le premier est utilisé, affiché dans « Source » avant de cliquer |

### Idées de micro-gains
- Assign+ : glisser une texture de l'explorateur directement sur la fenêtre = file node créé + assigné.
- Assign+ : « Pipette » : prendre le shader d'un objet du viewport et l'appliquer aux autres sélectionnés.

---

## Itération 0.9.0 - 2026-11-30 : zone Labo

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | **Labo** : scripts perso listés / décrits / lancés (un Ctrl+Z), étagère, édition, modèle | ✅ 🧪 |
| UI | Catégorie Labo 🧪 (couleur propre), badge « Expérimental », glisser-déposer de fichiers | ✅ |
| CODE | `tools/labo/labo.py` : description pure et testée (docstring, commentaires # et //, lignes recollées) | ✅ |
| INST | Dossier Labo réglable (Paramètres), peut être partagé avec l'équipe | ✅ 🧪 |
| DOC | `labo/README.md`, TESTS § 12, entonnoir : tension.osl / nb_camOverscan pointés vers le Labo | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Un script du Labo supprime ou casse quelque chose | Badge 🧪, bloc d'undo (si ses commandes sont annulables), exceptions attrapées ; conseil : Snapshot avant |
| OUT | 🟠 | Script qui n'est pas annulable (fichiers, préférences) | Dit dans l'infobulle et la doc : Ctrl+Z ne couvre que la scène |
| INST | 🟠 | Scripts de prod / de collègues publiés par erreur | Ils vivent hors du dépôt ; `check.py` refuse tout script dans `labo/` sauf l'exemple |
| OUT | 🟢 | Deux scripts de même nom (perso + exemple) | Le perso gagne |

### Idées de micro-gains (ajoutées au backlog)
- Labo : un script lancé souvent -> proposé « à passer dans l'entonnoir » (compteur de lancements).
- Labo : étape d'enchaînement « Script Labo » (scripts locaux seulement, jamais dans le JSON).

---

## Itération 0.8.3 - 2026-11-30 : copie par-dessus dans le même dossier

| Domaine | Amélioration / risque | Statut / prévention |
|---|---|---|
| INST | L'installeur oublie toujours la version en mémoire (même dossier ne veut pas dire même version) | ✅ (simulé) 🧪 |
| INST | Étagère : recharge si la VERSION sur le disque diffère de celle en mémoire | ✅ (simulé) 🧪 |
| INST | Anciens installeurs supprimés du dossier (la copie par-dessus ne les efface pas) | ✅ (simulé) 🧪 |
| INST 🟠 | Leçon : chaque correctif d'install doit être testé sur LA façon d'installer de Jérémie (copie par-dessus, même dossier réseau) | Scénario ajouté à `check.py`, à côté des deux précédents |

---

## Itération 0.8.2 - 2026-11-30 : la vraie cause du « toujours 0.4 »

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| INST | Installeur renommé par version (`INSTALL_JeremToolbox_0_8_2.py`) : le fichier glissé est TOUJOURS celui qui s'exécute | ✅ (simulé) 🧪 |
| INST | Les anciens dossiers de toolbox sont retirés du sys.path, les anciens installeurs oubliés | ✅ (simulé) 🧪 |
| CODE | `check.py` : nom de l'installeur = VERSION ; simulation du glisser-déposer de Maya | ✅ |
| DOC | Procédure de secours (Script Editor) ; règle ajoutée à CLAUDE.md | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| INST | 🔴 -> ✅ | Glisser un installeur de même nom qu'un précédent dans la même session : l'ancien s'exécute | Nom unique par version + test bloquant |
| INST | 🟠 | Leçon : la 0.8.1 a été testée sur le mauvais scénario (module de la toolbox en mémoire, pas l'INSTALLEUR en mémoire) | Le test simule désormais le mécanisme réel de Maya (import du fichier glissé par son nom) |
| INST | 🟢 | Oublier de renommer à la prochaine version | `check.py` échoue tant que le nom ne correspond pas à VERSION |

---

## Itération 0.8.1 - 2026-11-30 : correctif « réinstaller montre l'ancienne version »

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| INST | Installeur : dossier choisi prioritaire, ancienne version oubliée et ses fenêtres fermées | ✅ (simulé hors Maya) 🧪 |
| INST | Boutons d'étagère (2 + cartes) : même garde-fou à chaque clic | ✅ (simulé) 🧪 |
| INST | Alerte si plusieurs dossiers de toolbox dans Maya ; dossier affiché au survol de la version | ✅ 🧪 |
| CODE | Test de non-régression qui rejoue le bug (et qui échoue bien avec l'ancien code : vérifié) | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| INST | 🔴 -> ✅ | Réinstaller une nouvelle version dans un Maya qui a déjà chargé l'ancienne : l'ancienne reste active | Purge des modules d'un autre dossier + dossier en tête du sys.path, dans les 3 points d'entrée ; test bloquant |
| INST | 🟠 | Un `userSetup.py` ou un `.mod` d'une ancienne install remet l'ancien dossier au démarrage | Alerte « plusieurs dossiers » au lancement, avec les chemins ; INSTALL.md explique comment les retirer |
| INST | 🟢 | Les fenêtres ouvertes de l'ancienne version | Fermées par l'installeur avant de charger la nouvelle |

---

## Itération 0.8.0 - 2026-11-30 : Paramètres, nomenclature, passes de nettoyage

### Corrélation avec l'existant (état avant la version)

| Élément | Renamer | Contrôle | Création | Décision |
|---|---|---|---|---|
| `_grp` / `_mesh` / `_lgt` / `_cam` | ✅ | ❌ | ✅ en dur | nomenclature unique, contrôlée |
| Shader `_SH` (habitude de Jérémie) | ❌ | ❌ | ❌ **`_MAT` partout** | défaut `_SH`, `_MAT` en variante, tous les créateurs suivent |
| SG `_SG` | ❌ | ❌ | ⚠️ `_SG` ou `SG` collé selon l'outil | une règle : SG = nom du shader + `_SG` |
| Hiérarchie | - | ❌ | ✅ Scene Setup | vérification contre un preset de référence |
| Réglages génériques éparpillés (constantes, préférences par outil) | | | | registre `core/settings.py` + page Paramètres |

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | **Nomenclature** : 12 types, variantes, 9 règles, préréglages, JSON | ✅ 🧪 |
| OUT | **Passe de nettoyage** (Paramètres, Renamer, Scene Doctor, étape d'enchaînement) | ✅ 🧪 |
| OUT | Scene Doctor : Nomenclature + Hiérarchie ; Scene Setup : vérifier / référence ; Model Check : Nomenclature | ✅ 🧪 |
| OUT | Créateurs alignés sur la nomenclature (8 outils) | ✅ 🧪 |
| UI | **Page Paramètres** : 8 sections, « Utilisé par », enregistrement immédiat, exemples en direct | ✅ |
| UI | ⚙ dans l'en-tête de la toolbox | ✅ |
| CODE | `core/settings.py` (registre déclaratif) ; `core/nomenclature.py` (pur, testé) | ✅ |
| CODE | 11 réglages branchés dans les outils (colorspace, format, versions, snapshots, messages...) | ✅ 🧪 |
| CODE | `check.py` : 12 cas de nomenclature, conformes non signalés, choix de suffixe, réglages -> outils existants, hiérarchie | ✅ |
| DOC | `CONVENTIONS.md` réécrit (suffixes, variantes, règles minimales, hiérarchie) ; TESTS § 11 | ✅ |

### Passe UI / UX

| Constat | Correction |
|---|---|
| Fond clair dans les zones défilantes de la page Paramètres (textes et titres illisibles) | Règle de style commune : zones défilantes transparentes, page sur le fond sombre (protège aussi les autres fenêtres) |
| Barre de défilement horizontale sur la nomenclature | Désactivée, tableau à la largeur |
| Choisir un suffixe : risque de perdre l'ancien | L'ancien devient automatiquement une variante (renommée par la passe) |
| Comprendre l'effet d'une règle | Exemples en direct sous les règles |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Passe de nettoyage sur toute la scène : des centaines de renommages, scripts / références par nom cassés | Confirmation si rien n'est sélectionné, liste cochable AVANT, un seul Ctrl+Z ; noeuds référencés jamais touchés |
| OUT | 🟠 | Variante trop large (ex : `_sh` dans un nom propre « Brush_sh ») | Variantes éditables ; aperçu « pourquoi » ligne par ligne |
| OUT | 🟠 | Material Unifier retire maintenant aussi `_sh` comme bruit FBX | Même règle que les autres variantes de shader ; 🧪 sur un kit FBX |
| OUT | 🟠 | Hiérarchie « stricte » trop bavarde sur une scène de lighting | Réglage « Signaler les groupes racine hors du preset » désactivable ; preset de référence au choix |
| CODE | 🟠 | Constantes de suffixes lues à l'import des vieux outils (Texture Builder, Material Unifier) | `sync_nomenclature()` relu à chaque ouverture de l'outil |
| CODE | 🟢 | Préférences d'avant v0.8 | Clés reprises telles quelles (`snapshot_before_danger`, `shader_library_dir`...) : rien n'est perdu |

---

## Itération 0.7.0 - 2026-11-30 : Path Mapper, StandIn Tools, micro-gains, cohérence design

### Corrélation avec l'existant

| Demande | Décision |
|---|---|
| Path Mapper (prévu en greffe du Texture Manager) | Devient un **outil** : il couvre StandIns, caches, IES, références, pas seulement les textures. Le Texture Manager y renvoie par un bouton, Scene Doctor aussi (Textures introuvables, Références déchargées). Le « Repath » du Texture Manager reste pour un remplacement rapide de texte |
| StandIn Tools | 3 scripts -> 1 outil à onglets (Exporter / Scène / Boucle). Path Mapper gère leurs chemins |
| Micro-gains | Greffés dans l'existant (barre Plus, Scene Doctor, Checklists, cartes, Grid Fill, champs de dossier), aucun outil de plus |
| Cohérence design | Charte écrite + vérifiée ; habillage des fenêtres cmds plutôt que réécriture (risque, non testable hors Maya) |

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | **Path Mapper** : 8 familles de chemins + références, aperçu, devinette de règles, JSON | ✅ 🧪 |
| OUT | **StandIn Tools** : export (4 modes d'options), remplacement, versions, boucles | ✅ 🧪 |
| OUT | Sélections : même matériau, même taille (±5 %, tourné), tout le caché | ✅ 🧪 |
| OUT | Rendre la sélection (région du Render View calculée depuis la caméra) | ✅ 🧪 |
| UI | Scene Doctor : « → <outil> » par ligne + bouton Model Check | ✅ 🧪 |
| UI | Checklists : lancer un enchaînement, cocher si tout passe ; cartes : « Ajouter comme étape » | ✅ 🧪 |
| UI | Grid Fill au clavier ; dossiers récents ▾ (Ingest, StandIn, UDIM) | ✅ 🧪 |
| UI | **Cohérence** : gros bouton principal dans 7 fenêtres de plus, libellés français, titres de section, style ▾, vert parasite retiré (Light Tools) | ✅ |
| UI | **Habillage des 13 fenêtres cmds** : en-tête commun, couleurs, titre | ✅ 🧪 |
| CODE | `ui/cmds_skin.py` (zone de menu de la fenêtre : l'arbre des contrôles Maya n'est pas touché) | ✅ |
| CODE | `check.py` : tests Path Mapper, StandIn, sélections, région, liens ; **lint de charte** | ✅ |
| DOC | `docs/DESIGN.md` ; TESTS.md § 10 ; entonnoir mis à jour | ✅ |

### Passe UI / UX : critique (audit de 19 fenêtres Qt)

| Constat | Correction |
|---|---|
| Action principale en petit bouton vert dans les outils les plus anciens, gros dégradé dans les récents | Gros bouton partout où il y a UNE action principale ; Transform Tools / Light Tools (boîtes à gestes) restent sans gros bouton, c'est voulu |
| Scene Doctor : « Tout réparer (sûr) » en ROUGE (contradiction) | Gros bouton TOUT RÉPARER (SÛR) ; Analyser en plat (l'analyse est automatique à l'ouverture) |
| Titres de section : gros titres h2 ici, cadres là | Style « section » (petit, gras, filet) = même rendu que les titres de cadre |
| Anglais : Arrange / Sort / Rectify / Rotate / STRAIGHT UVs / Repath / Exposure / Reset / INGEST | Français partout ; un lint empêche le retour |
| Bouton ▾ des récents rendu en carré blanc | Style QToolButton commun |
| Light Tools : « +1 stop » seul en vert | Neutre comme ses voisins |
| Fenêtres cmds sans en-tête, ni « Quand », ni aide | En-tête commun posé à l'ouverture |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Path Mapper : une règle trop large (« C:/ ») remappe tout | Aperçu obligatoire à l'écran + « seulement si le nouveau fichier existe » par défaut + un Ctrl+Z |
| OUT | 🟠 | Références rechargées : pas d'annulation | Confirmation explicite ; famille décochée par défaut |
| OUT | 🟠 | StandIn : `arnoldExportAss` diffère entre versions de MtoA (gz, plage) | Vérification du fichier écrit, gz fait à la main au besoin (repris d'ASS_increment) ; 🧪 |
| OUT | 🟠 | Masque d'export « asset » (géométrie + shaders) : un .ass sans lights alors qu'on les voulait | Case « Tout exporter (lights, caméra...) » |
| OUT | 🟠 | Rendre la sélection : convention de la région du Render View (haut / bas) à confirmer | Calcul isolé et testé ; seule l'orientation est 🧪 |
| UI | 🟠 | Habillage cmds : une fenêtre à hauteurs fixes pourrait se couper si la police change | Feuille de style « légère » : aucune taille ni marge modifiée ; scénario 10.13 pour le vérifier |
| UI | 🟢 | Une fenêtre cmds qui a sa propre barre de menus | L'en-tête n'est pas posé (on ne remplace jamais une vraie barre de menus) |
| CODE | 🟢 | Le lint de charte bloque un libellé légitime | Liste courte de mots anglais ; les noms propres Maya / Arnold passent |

---

## Itération 0.6.0 - 2026-11-30 : Model Check, Enchaînements, backlog

### Corrélation avec l'existant (décidé avant d'écrire)

| Demande | Upgrade ou nouveau ? | Décision |
|---|---|---|
| Quality check de modélisation (modelChecker, MIT) | **8 contrôles sur ~27 recoupent Scene Doctor** ; le reste (lamina, aire nulle, non-manifold, pôles, UV à cheval...) est nouveau et au niveau composant | Nouvel outil **Model Check** (asset, géométrie). Les contrôles communs **appellent le Scene Doctor** (même règle, même réparation). Chaque problème renvoie vers NOTRE outil qui le règle |
| Page d'enchaînements type recette | Nouveau : ni Checklists (cases à cocher à la main) ni Recettes (doc) n'exécutent | Outil **Enchaînements** qui réutilise les fonctions existantes sans fenêtre. Recettes et enchaînements fournis se répondent (tableau dans RECETTES.md) |
| Remplacer le shader de la sélection | Upgrade de Shader Library | Bouton de plus ; branche le nouveau shader sur les SG existants |
| Damier automatique | Upgrade d'UV Straighten | 2 options, préférences retenues |
| UDIM : glisser-déposer | Upgrade de Smart Assign | Toute la fenêtre accepte le dépôt |
| Empreinte d'instance + UV | Upgrade de Transform Tools | Même fonction, plus stricte ; ancienne règle gardée en bouton « UV libres » |
| Ingest : plusieurs modèles, par lot | Upgrade d'Ingest | Fenêtre de choix + case PAR LOT (cochée toute seule si on dépose un dossier d'assets) |
| GIF | Choix de Jérémie : **on garde les GIF illustratifs** | Nouveaux GIF Model Check et Enchaînements dans le même style |

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | **Model Check** : 27 contrôles, 4 profils + perso, sélection des composants fautifs, réparations, liens, rapport JSON | ✅ 🧪 |
| OUT | **Enchaînements** : 24 étapes, 6 enchaînements fournis, barrières, pause, snapshot auto, un Ctrl+Z, étagère, JSON | ✅ 🧪 |
| OUT | Shader Library : remplacer le shader de la sélection (par face compris) | ✅ 🧪 |
| OUT | Ingest : choix du modèle, tous les modèles, PAR LOT (un asset cassé ne bloque pas le lot) | ✅ 🧪 |
| OUT | Empreinte d'instance avec hash des UV | ✅ 🧪 |
| UI | UV Straighten : damier à l'ouverture / retiré à la fermeture ; motif et répétition retenus | ✅ 🧪 |
| UI | Smart Assign : glisser-déposer du dossier ou d'une texture n'importe où sur la fenêtre | ✅ 🧪 |
| UI | Ingest : un seul gros bouton INGEST, dossier d'export sur une ligne | ✅ |
| UI | GIF illustratifs Model Check + Enchaînements ; icônes Model Check, Enchaînements | ✅ |
| CODE | `maya_utils.quiet()` : pas de bulles viewport pendant un enchaînement | ✅ |
| CODE | Model Check : UNE passe par mesh (faces, arêtes, sommets, UV) pour tous les contrôles actifs | ✅ |
| CODE | `shortcuts.add_command_to_shelf` (étagère générique) | ✅ |
| CODE | `check.py` : tests purs Model Check (tuiles, plages, bordures, profils, liens, réparations), Enchaînements (validation, étapes, fournis), Ingest par lot / choix du modèle (dossier temporaire), hash UV | ✅ |
| DOC | `docs/THIRD_PARTY.md` (licence MIT de modelChecker) ; entonnoir final (`INVENTAIRE.md` § 4) ; TESTS.md (Model Check, Enchaînements, nouveautés) ; RECETTES.md -> enchaînements | ✅ |

### Passe UI / UX (captures) : critique et corrections

| Constat | Correction |
|---|---|
| Enchaînements : noms longs coupés + barre de défilement horizontale à gauche | Retour à la ligne, pas de défilement horizontal, colonne plus large |
| Enchaînements fournis triés par ordre alphabétique (« Avant rendu » en premier) | Ordre de travail (01 Nettoyer un import -> 06 Exporter le set dress) |
| Enchaînements : liste d'étapes trop courte, journal trop haut | Étapes prioritaires (stretch), journal 110 px, fenêtre 780 x 740 ; texte d'accueil dans le journal |
| UV Straighten : cases du damier collées aux boutons | Espacement |
| Ingest : « ... » sur une demi-colonne | Ligne champ + bouton |
| Model Check : la gravité doit se lire sans légende | Couleurs (rouge erreur, orange à vérifier, gris info), ✔ vert quand le contrôle passe |
| Model Check : on sait sur quoi on agit ? | Ligne vivante : « N élément(s) sélectionné(s) » ou « TOUTE la scène » |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Un enchaînement qui supprime (Scene Doctor) lancé sur la mauvaise scène | Snapshot automatique avant toute étape rouge ; un seul Ctrl+Z ; étapes rouges en rouge dans la liste |
| OUT | 🔴 | Enchaînement importé d'un collègue qui exécuterait du code | **Aucune étape de code libre** : seules les étapes du catalogue ; étape inconnue ignorée et signalée |
| OUT | 🟠 | Une étape échoue au milieu : scène à moitié traitée | « Arrêt à la 1re erreur » coché par défaut + Ctrl+Z global ; journal par étape |
| OUT | 🟠 | Save +1 à l'intérieur du bloc d'undo : Ctrl+Z ne « dé-sauve » pas le fichier | Documenté ; le fichier _v+1 reste, la scène revient |
| OUT | 🟠 | Model Check « UV qui se chevauchent » lent sur de gros meshes | Marqué « (lent) », désactivé dans les profils rapides |
| OUT | 🟠 | Remplacer le shader : l'ancien reste dans la scène | Voulu (rien n'est perdu) ; Scene Doctor > Shaders inutilisés le supprime |
| OUT | 🟠 | Ingest par lot : 50 assets = beaucoup de mémoire dans un seul bloc d'undo | Message de progression ; P2 : option « un Ctrl+Z par asset » pour les très gros lots |
| OUT | 🟢 | Empreinte UV plus stricte : moins de copies trouvées | Bouton « Même géométrie (UV libres) » pour l'ancienne règle |
| CODE | 🟠 | Ordre des sélections composants (faces / arêtes) entre versions de Maya | `selectType` via MEL dans un try ; 🧪 |
| INST | 🟢 | Code tiers dans un dépôt public | Licence MIT recopiée dans docs/THIRD_PARTY.md, origine dans la fiche de l'outil |

---

## Itération 0.5.0 - 2026-11-30 : Modeling & UV, UDIM, réglages JSON, tests

### Corrélation avec l'existant (décidé avant d'écrire)

| Demande | Upgrade ou nouveau ? | Décision |
|---|---|---|
| Straight UVs (redresser, ranger, damier, transfert) | Nouveau (aucun outil UV) | **UV Straighten**, déplacé dans une nouvelle catégorie Modeling & UV |
| NGon Fixer | Nouveau, mais **recoupe Scene Doctor** | Outil Modeling + contrôle « N-gons » dans Scene Doctor qui y renvoie |
| UDIM Texture Assigner | **Upgrade** d'Assign by Mesh Name (même geste : assigner automatiquement) | Renommé **Smart Assign**, 2e onglet « Par tuile UDIM ». L'onglet d'origine est intact |
| Grid Fill | Nouveau | Outil Modeling, briques partagées avec NGon Fixer (`tools/modeling/topo.py`) |
| JSON import / export | Transversal | `core/settings_io.py` : tous les réglages + presets nommés par outil (Wetness en premier) |
| 2e icône d'étagère | Oui : 3 outils modeling, utilisés à part du set dress | Bouton « JTB Modeling » : la toolbox ouverte sur Modeling & UV |

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | **UV Straighten** : STRAIGHT UVs (H/V), Rectify Selected, Rotate 90/180, Arrange, Sort, damier 8 motifs + perso + répétition, transfert d'UV multiple | ✅ 🧪 |
| OUT | **NGon Fixer** : trouver / convertir, compteurs, courbure suivie, motif tournable, un seul Ctrl+Z | ✅ 🧪 |
| OUT | **Grid Fill** : Auto / Quad / Triangle, Segments, Offset, Relax, rotation, aperçu en direct, Valider = merge | ✅ 🧪 |
| OUT | **Smart Assign UDIM** : un aiStandardSurface par tuile, faces assignées par centre UV, colorspaces OCIO, normal via aiNormalMap, Reset vers les shaders d'avant | ✅ 🧪 |
| OUT | Scene Doctor : contrôle « N-gons » | ✅ 🧪 |
| OUT | **Crash Test** : scène neuve pleine de problèmes volontaires (7 groupes de test) | ✅ 🧪 |
| OUT | P2 livrés : suffixes éditables (Texture Manager), vignette Arnold sphère (Shader Library), revue matériau <-> textures + export .ma/vignette (Ingest) | ✅ 🧪 |
| UI | Copier ⇄ / Coller ⇄ (Maya Clipboard) dans la barre d'actions, mode **Présentation** dans la barre VUE | ✅ 🧪 |
| UI | Nouveaux widgets communs : `big_button` (un seul bouton principal en dégradé par fenêtre), `stat_box` (compteurs) | ✅ |
| UI | Presets Wetness : Bruine, Averse, Après la pluie + Sauver / Supprimer les siens | ✅ 🧪 |
| UI | Icônes : NGon Fixer, Grid Fill, Crash Test, catégorie Modeling, étagère Modeling, réglages. GIF : NGon Fixer, Grid Fill, UV | ✅ |
| CODE | `tools/modeling/topo.py` partagé ; `core/thumbnail.py` ; `core/settings_io.py` ; `tools/shading/udim_assign.py` | ✅ |
| CODE | `check.py` : tests purs topologie (convexité, rayons, centre courbe), segments auto, tuiles UDIM, types de maps, réglages JSON | ✅ |
| INST | 2e bouton d'étagère créé par le même glisser-déposer | ✅ 🧪 |
| INST | Commit intermédiaire poussé en cours d'itération (sauvegarde en cas de coupure) + note de reprise dans le JOURNAL | ✅ |
| DOC | `docs/TESTS.md` : scénarios rapides par outil sur la scène Crash Test ; checklist « Test de la toolbox » | ✅ |

### Passe UI / UX (captures `dev/ui_preview.py`) : critique et corrections

| Constat | Correction |
|---|---|
| Grid Fill avait **deux** gros boutons dégradés (AUTO FILL et VALIDER) : on ne sait plus lequel est l'action principale | AUTO FILL reste le bouton principal ; VALIDER devient un bouton vert secondaire avec ✔ |
| Rotation de Grid Fill = compteur 0/1, alors que c'est un oui / non | Case « Tourner le motif d'un cran », comme dans NGon Fixer (même mot, même geste) |
| UDIM : risque de nommer les shaders au hasard | Nom deviné depuis les textures (Rock_...), modifiable |
| NGon Fixer : l'artiste ne sait pas sur quoi il agit | Ligne vivante « 3 objet(s) mesh sélectionné(s) » rafraîchie toute seule |
| Smart Assign : la ligne de statut du bas montre le résultat de l'onglet « Par nom » même sur l'onglet UDIM | Accepté pour l'instant (le statut affiche toujours le dernier clic). P3 : statut par onglet |
| Barre d'actions : 11 boutons + Plus, limite atteinte à 600 px | Plus de bouton ajouté dans la barre ; les nouveautés vont dans Plus ou dans les catégories |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 | Aperçu en direct de Grid Fill = annuler puis refaire : pourrait annuler un geste de l'artiste | On n'annule que si la dernière entrée d'undo est NOTRE bloc nommé `jtbGridFill`, sinon l'aperçu s'arrête et le dit |
| OUT | 🟠 | NGon Fixer sur un n-gon non plan ou dégénéré : quads tordus | Concave -> triangulation + Quadrangulate ; boucle protégée (arrêt si aucun progrès) ; un seul Ctrl+Z |
| OUT | 🟠 | Grid Fill : l'index de la face créée par Fill Hole est supposé être le dernier | Vérifié (face count avant / après) ; erreur claire si aucune face n'a été créée |
| OUT | 🟠 | UDIM : face à cheval sur deux tuiles | Tuile du **centre** UV de la face ; signalé dans la fiche |
| OUT | 🟠 | UDIM : une tuile utilisée sans texture | Laissée telle quelle et listée dans le message |
| OUT | 🟢 | Presets Wetness d'un collègue avec des clés inconnues | Clés inconnues ignorées, clés absentes = valeur actuelle |
| CODE | 🟠 | Import de réglages JSON d'une autre version | Fichier signé (`format`), refusé sinon ; fusion par défaut (rien n'est effacé) |
| CODE | 🟠 | `polyCloseBorder` / `polyExtrudeFacet` : options qui diffèrent selon la version de Maya | 🧪 à tester en 2022 et 2025 ; fallback à prévoir si un flag manque |
| INST | 🟢 | Le bouton « JTB Modeling » doublé si on réinstalle | L'installeur supprime les boutons de même nom avant de les recréer |

---

## Itération 0.4.0 - 2026-11-30 : bibliothèque de shaders

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | **Shader Library** : enregistrer / ranger / rechercher / importer / importer et assigner | ✅ 🧪 |
| OUT | 5 shaders livrés (3 verres, 1 métal packé, 1 roche en couches), décrits et taggés | ✅ |
| UI | Arborescence par catégorie avec vignettes, recherche, fiche (description, tags, textures) | ✅ |
| UI | Vignette automatique par capture du viewport à l'enregistrement | ✅ 🧪 |
| CODE | **Nettoyeur de .ma** testable hors Maya, utilisé par la bibliothèque et Ingest | ✅ |
| CODE | Import suivi par UUID (aucun noeud perdu si Maya renomme) | ✅ |
| CODE | `check.py` : scan des `.ma` + test du nettoyeur | ✅ |
| DOC | `shader_library/README.md`, recette « Lookdev rapide », fiche outil | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🔴 -> ✅ | Un .ma de prod importé écrasait OCIO / résolution / AOV de la scène | Nettoyeur appliqué à l'import, toujours (même pour un fichier ancien ou externe) |
| OUT | 🟠 | Textures des shaders livrés absentes (non versionnées) | Relink automatique : dossiers mémorisés, `textures/`, « Dossier de textures ». Le rapport compte les manquantes |
| OUT | 🟠 | Un SG livré garde des AOV custom (`RGBA_spotlight`, `SP`) absents de la scène | Inoffensif (AOV ignorés), à nettoyer si gênant. P3 : option « retirer les AOV du SG » |
| OUT | 🟢 | La vignette par playblast montre tout le viewport, pas seulement le shader | Isoler l'objet avant d'enregistrer. P2 : rendu sphère Arnold automatique |
| INST | 🟠 | Bibliothèque perso dans le dépôt public : un shader enregistré avec chemins complets serait publié | Case « chemins réduits » cochée par défaut dans le dépôt + `check.py` bloque tout chemin studio dans un `.ma` |

---

## Itération 0.3.0 - 2026-11-30 : gagner du temps partout, Ingest, garde-fous

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Barre **MAYA** : 10 fenêtres en un clic + menu Plus (6 autres) | ✅ |
| UI | Barre **VUE** : 8 bascules du viewport (textures, wire, x-ray, gris, géo seule, lumières, polys, cadrer partout) | ✅ 🧪 |
| UI | Clic droit sur un outil : étagère, raccourci clavier, commande Python | ✅ 🧪 |
| UI | Menu **Plus** des actions : dossier, snapshots, copier noms / chemin, réglage du snapshot | ✅ |
| UI | Ingest : glisser-déposer du fichier dans la fenêtre | ✅ |
| OUT | **Ingest** : n'importe quel asset -> géo propre, échelle, textures, aiStandardSurface | ✅ 🧪 |
| OUT | **Anti-tiling** natif + bibliothèque OSL | ✅ 🧪 |
| OUT | **Snapshot** + **Grouper intelligent** | ✅ 🧪 |
| OUT | Scene Doctor : meshes sans UV, UV sets vides, textures sans .tx, aperçu des doublons | ✅ 🧪 |
| OUT | Wetness : coulures en espace objet + recalcul auto, relief aplati dans les flaques | ✅ 🧪 |
| CODE | Garde-fou : Snapshot proposé avant les outils « SAUVEGARDE AVANT » | ✅ |
| CODE | Garde-fou : avertissements au lancement (Maya < 2022, Python < 3.7, Arnold) | ✅ |
| CODE | Garde-fou : extraction zip protégée contre les chemins `../` (testé) | ✅ |
| CODE | `dev/check.py` construit toutes les fenêtres Qt + tests Ingest / zip / raccourcis | ✅ |
| CODE | Compat **PySide6** (Maya 2025) : `QActionGroup`, `exec` (bug trouvé par le test UI) | ✅ |
| CODE | Bug d'origine Thumb Cam (`_lighting_grp` absent) corrigé | ✅ |
| DOC | `docs/RECETTES.md` : 7 workflows complets | ✅ |
| DOC | Règle « micro-gains de temps à chaque itération » dans CLAUDE.md | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Ingest, échelle auto : un petit objet réellement en cm (une tasse de 4 cm) serait agrandi x100 | Hauteur avant / après dans le rapport. Forcer « x1 » dans la fenêtre. Ctrl+Z |
| OUT | 🟠 | Ingest, correspondance « approchée » : un matériau peut recevoir les textures d'un set voisin (`Material.001` vs `material_0`) | Rapport « exact / approché » par matériau. P2 : choix manuel dans un tableau avant conversion |
| OUT | 🟠 | Ingest : un zip qui contient plusieurs modèles, seul le plus probable est importé | Les autres sont listés dans le rapport. P2 : liste de choix dans la fenêtre |
| OUT | 🟠 | Ingest : grosses archives, temps d'extraction et index de textures plafonné à 5 000 images | Plafond volontaire (garde-fou). À surveiller |
| OUT | 🟠 | Raccourci clavier : active le jeu « JeremToolbox_Hotkeys » si le jeu par défaut était actif | Copie exacte du défaut, aucun raccourci Maya perdu. Documenté |
| OUT | 🟢 | Anti-tiling : textures dont l'alpha est utilisé ignorées | Listées dans le Script Editor |
| OUT | 🟢 | Wetness : en espace objet, un objet couché (rotation X/Z) coule selon son propre axe Y | Rare en set dress. Documenté |
| OUT | 🟢 | Barre VUE : sans focus sur une vue, la bascule s'applique à toutes les vues | Voulu (cliquer dans la toolbox retire le focus aux vues) |
| CODE | 🟢 | Noms d'attributs MtoA à confirmer : aiUvTransform (`passthrough`, `rotate`, `offset`), aiUserDataFloat, aiStateVector Po / Ns | Détection par plusieurs noms + messages. 1er test Maya |
| CODE | 🟢 | Scripts intégrés : imports inutiles signalés par pyflakes | Inoffensif, laissé tel quel pour ne pas toucher au code d'origine |

---

## Itération 0.2.0 - 2026-11-30 : risques prioritaires, P1, aperçus animés

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | 🔴 Scene Doctor > Shaders inutilisés : suppression limitée aux noeuds listés et à leur réseau exclusif (plus de « Delete Unused Nodes ») | ✅ 🧪 |
| OUT | 🟠 Copies -> instances : empreinte géométrie + shaders (par face) + hiérarchie. Les copies différentes sont ignorées avec leur raison | ✅ 🧪 |
| OUT | 🟠 Wetness : échelle de scène (cm / m / dm / mm) et sommets des coulures convertis en cm | ✅ 🧪 |
| OUT | P1 : nouvel outil **Assign by Mesh Name** (workflow Substance « un mesh = un jeu de textures »), avec aperçu avant d'assigner | ✅ 🧪 |
| UI | **Aperçus animés** : GIF dans l'aide **?** et dans le panneau du bas au survol | ✅ |
| UI | 7 GIF illustratifs générés (`dev/gen_previews.py`). Captures perso prioritaires | ✅ |
| UI | Section **Récents** (6 derniers outils) | ✅ |
| UI | Bouton d'aide : la mention « + aperçu animé » indique qu'un GIF existe | ✅ |
| CODE | Recharger ferme les fenêtres d'outils ouvertes avant de recharger le code | ✅ |
| DOC | Fiches, CHANGELOG, JOURNAL, INVENTAIRE et ce journal mis à jour | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Purge exclusive : un noeud relié uniquement par un script ou une expression (pas par une connexion) pourrait être vu comme inutilisé | Les noeuds `script` et les types système sont exclus. Ctrl+Z possible. À surveiller au 1er test |
| OUT | 🟠 | Empreinte d'instance : deux copies identiques mais avec des UV différentes sont considérées comme identiques | P2 : ajouter un hash des UV si un cas réel apparaît |
| OUT | 🟠 | Assign by Mesh Name : un shader nommé `Wall_MAT` touche TOUS les meshes nommés `Wall` / `Wall_MESH`, dans tous les groupes | Aperçu obligatoire + option « seulement dans la sélection » |
| OUT | 🟢 | Wetness : l'hypothèse « Arnold voit des cm » est à confirmer quand l'unité de travail n'est pas le cm | Noté au JOURNAL. Le choix d'échelle corrige le look des bruits dans tous les cas |
| UI | 🟢 | Les GIF livrés sont des illustrations, pas des captures Maya | Documenté. Remplacer par de vraies captures au fil de l'eau (dossier perso prioritaire) |
| UI | 🟢 | Le panneau du bas devient étroit quand un GIF s'affiche (texte à faire défiler) | P3 : panneau d'aide repliable ou plus haut |
| CODE | 🟢 | Les outils intégrés (fenêtres `cmds`) restent ouverts après Recharger | Fermer à la main. P2 : registre des noms de fenêtres `cmds` à fermer |

---

## Itération 0.1.0 (suite 2) - 2026-11-30

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Recherche insensible aux accents : « scene » trouve « Scène », « eclairage » trouve « éclairage » | ✅ |
| UI | Renamer : une regex invalide affiche une erreur rouge au lieu d'échouer en silence | ✅ |
| OUT | Transform Tools > Poser sur la surface : rayons lancés seulement depuis le bas de l'objet, 1 500 au maximum. Avant, un rocher de 100 000 vertices lançait 100 000 rayons et pouvait figer Maya | ✅ 🧪 |
| INST | Installeur : chemin du dossier correctement échappé (apostrophes, accents, espaces). Le dossier peut être posé n'importe où | ✅ |
| CODE | `dev/check.py` refuse tout chemin studio ou e-mail dans le dépôt (dépôt public) | ✅ |
| CODE | `dev/check.py` vérifie que `docs/TOOLS.md` est à jour avec le registre | ✅ |
| DOC | Création de ce journal d'améliorations, et règle « mettre à jour à chaque itération » dans `CLAUDE.md` et `docs/CONVENTIONS.md` | ✅ |

---

## Itération 0.1.0 (suite 1) - 2026-11-30 : Wetness v2

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Wetness : taches façon marbre (aiNoise + distorsion), flaques au sol, coulures en V depuis le haut de chaque objet, texture de coulures possible | ✅ 🧪 |
| OUT | Wetness : aperçu de chaque étape du masque dans l'IPR (Final / Taches / Flaques / Coulures) | ✅ 🧪 |
| UI | Wetness : réglages groupés par thème (Pluie, Taches, Coulures, Matériau), zone défilante | ✅ |
| CODE | Recette du masque mise au point hors Maya (`dev/preview_wetness.py`) avant la traduction en noeuds | ✅ |
| INST | Version renumérotée 0.1.0 | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Les noms de sorties MtoA (`outValueY`, `outValue`) peuvent différer selon la version | L'outil essaie plusieurs noms et prévient s'il ne trouve rien. À confirmer au 1er test (JOURNAL) |
| OUT | 🟠 | Coulures fausses après déplacement ou scale d'un objet (le sommet est mémorisé) | Bouton « Coulures : recalculer les sommets ». P2 : recalcul automatique au moment de « Mouiller » |
| OUT | 🟠 | Échelles pensées pour une scène en cm : en m, taches et coulures 100 fois trop grandes | P2 : lire l'unité de la scène (`cmds.currentUnit`) et compenser |
| OUT | 🟢 | Texture de coulures en triplanaire : orientation à vérifier sur les faces X / Z | P2 : exposer la rotation si besoin |
| OUT | 🟢 | Deux shaders de même nom court dans deux namespaces différents | Les noeuds créés gardent le namespace du shader, pas de collision attendue. À surveiller |

---

## Itération 0.1.0 - 2026-11-30 : refonte

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Fenêtre unique dockable : catégories, recherche, favoris, actions rapides | ✅ |
| UI | Chaque outil affiche « Quand l'utiliser », une pastille de risque et une aide **?** | ✅ |
| UI | 41 icônes cohérentes (une couleur par catégorie), thème sombre aligné sur Maya | ✅ |
| OUT | 80 boutons + 26 scripts -> 23 outils + 6 actions rapides (détail dans INVENTAIRE.md) | ✅ |
| OUT | Nouveaux : Scene Doctor, Renamer, Texture Manager, Transform Tools, Checklists, Wetness | ✅ 🧪 |
| OUT | Un clic = un Ctrl+Z, noeuds référencés et noeuds par défaut jamais touchés | ✅ |
| CODE | Registre unique -> UI + doc générées, impossible qu'elles divergent | ✅ |
| CODE | Socle commun : `core/` (Qt, undo, colorspaces, noms, préférences) | ✅ |
| CODE | 100 % Python 3.7 (vérifié par vermin), PySide2 / PySide6 automatique | ✅ |
| INST | Installeur glisser-déposer + étagère | ✅ |
| INST | Aucun chemin studio, aucun outil tiers (dépôt public) | ✅ |
| DOC | README, TOOLS (généré), INSTALL, CONVENTIONS, INVENTAIRE, OSL, JOURNAL | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| CODE | 🔴 | **Rien n'a encore tourné dans un vrai Maya** : tests hors Maya uniquement (faux module maya) | Protocole de premier test dans JOURNAL.md. Chaque outil passe à ✅ seulement après un test réel |
| OUT | 🔴 | Scene Doctor > « Shaders / SG inutilisés » appelle `MLdeleteUnused`, qui peut aussi supprimer des noeuds utilitaires non branchés gardés exprès | Pastille + Save +1 conseillé. P1 : n'effacer que les noeuds listés, sans `MLdeleteUnused` |
| OUT | 🔴 | Scene Doctor > « Historique » supprime aussi les déformeurs et les rigs | Pas inclus dans « Tout réparer (sûr) », manuel seulement, explication dans la fiche |
| OUT | 🟠 | Scene Doctor > « Noms en double » renomme en `_01`, `_02`... : des scripts ou exports qui visent l'ancien nom ne le trouvent plus | Manuel seulement. P2 : aperçu des nouveaux noms avant d'appliquer |
| OUT | 🟠 | Transform Tools > « Copies -> instances » supprime les copies : leurs shaders, attributs ou enfants propres sont perdus | P1 : vérifier que copies et master ont le même shader, et prévenir sinon |
| OUT | 🟠 | Texture Manager > AUTO : rôle deviné par le nom. Les suffixes d'une lettre (`_D`, `_N`, `_R`) ne sont volontairement pas reconnus | Ligne marquée « ? » + compteur « non devinées ». P2 : table de suffixes éditable |
| OUT | 🟠 | Renamer en scène entière avec préfixe / numérotation renommerait tout | Confirmation obligatoire si rien n'est sélectionné |
| OUT | 🟢 | Thumb Cam : les patchs v1.5 s'appliquent par-dessus la v1.4 (fonctions remplacées au chargement) | P2 : fusionner les patchs dans le code |
| CODE | 🟠 | Outils intégrés très longs (Material Unifier 3 200 lignes, Texture Builder 2 000) avec leurs propres helpers en double (colorspaces, noms) | P2 : brancher progressivement leurs helpers sur `core/`, sans changer leur comportement |
| CODE | 🟠 | « Recharger » pendant qu'une fenêtre d'outil est ouverte : ses boutons pointent encore vers l'ancien code | Fermer les outils avant de recharger. P2 : `reload_toolbox` ferme les fenêtres connues |
| UI | 🟢 | Les outils intégrés (fenêtres `cmds`) n'ont pas le même look que les outils Qt | P3 : habillage commun (en-tête Quand / ?) via un wrapper |
| UI | 🟢 | La fenêtre dockée n'est pas restaurée au redémarrage de Maya | Bouton de l'étagère. P3 : `uiScript` du workspaceControl |
| UI | 🟢 | Petits écrans : la fenêtre Wetness fait 820 px de haut | Zone défilante. P3 : sections repliables |
| INST | 🟠 | Le bouton de l'étagère retient l'emplacement du dossier : s'il est déplacé, le bouton ne marche plus | Documenté. Refaire le glisser-déposer |
| INST | 🟢 | Les tags / releases ne peuvent pas être poussés depuis la session Claude | Jérémie crée la release sur GitHub (Releases > Draft a new release) |
| DOC | 🟢 | `docs/TOOLS.md` à régénérer après chaque modification du registre | Vérifié automatiquement par `dev/check.py` |

---

## Backlog par domaine

Repris et réordonné à chaque itération. Un point fait passe dans l'itération concernée ci-dessus.

### UI / UX
| Prio | Amélioration |
|---|---|
| P3 | GIF illustratifs gardés (choix de Jérémie) ; une vraie capture perso peut les remplacer (Documents/maya/jerem_toolbox/previews/) |
| P2 | GIF d'aperçu pour Ingest, Anti-tiling, Grouper, barres MAYA / VUE |
| P1 | Retours de Jérémie sur la nouvelle barre / l'Accueil / la Santé (v0.15) avant la phase 3 |
| P1 | Retours de Jérémie sur le gabarit v0.16 (⋯, Assign+ à onglets, fenêtres portées) |
| P1 | Retours de Jérémie sur les 4 fenêtres portées en v0.23 (Organizer, Thumb Cam, Texture Builder, Unifier) |
| P3 | Retirer le code des anciennes fenêtres cmds quand les fenêtres Qt auront tourné en studio |
| P3 | Sections repliables dans les longues fenêtres, panneau d'aide plus haut |
| P3 | Restauration de la fenêtre dockée au redémarrage de Maya |
| P3 | Quick Sets / Model Check : fenêtre moins haute à vide (audit C4 : 47-49 % vide avant résultats) |

### Outils
| Prio | Amélioration |
|---|---|
| P2 | Breakup Edges : alerte « shader partagé par N objets » ; aiNormalMap ajouté tout seul si une texture est branchée en direct (proposés v0.26) |
| P2 | Rapport de modifs : comparer deux fichiers sans scène ouverte ; diff des attributs des objets (aiSubdiv, opacité...) |
| P2 | Render Layers : règle par set Maya ou par shader ; aperçu des règles dans le tableau avant APPLIQUER |
| P1 | Retours du premier test Maya (tous les outils marqués 🧪) |
| P3 | Shader Library : option « retirer les AOV du SG » à l'import |
| P2 | Anti-tiling : rotation par quarts de tour (briques, planches) |
| P3 | Place Decals / Cables (ancienne toolbox) si le besoin revient |
| P1 | Entonnoir : Decal Painter, puis greffes P2 (renommer les file nodes, namespaces) ; Combiner fait en 0.14 |
| P2 | Ingest par lot : option « un Ctrl+Z par asset » pour les très gros lots |
| P3 | Export par Asset : format .abc |
| P1 | Asset propre : premier essai dans Maya (TESTS §40) ; puis vignette Thumb Cam à côté du fichier |
| P2 | Asset propre : textures aiImage ; option « nom de fichier sans suffixe de type » |
| P2 | Calques lighting / set dress dans une barre au-dessus du time slider (propositions faites, en attente de choix) |
| P2 | Grid Fill : remplir plusieurs trous d'un coup (une arête par trou) |
| P1 | Brick Wall : retours du premier mur dans Maya (blocs, faces, sculptées, export Houdini) |
| P2 | Brick Wall : rangs de chant, linteaux et arcs (harpage fait en 0.19) |
| P2 | Render Passes : caméra par pass, suivre les éléments par UUID, une pass par lumière, rendu de toutes les passes |
| P1 | Render Layers v0.24 : premier essai dans Maya 2022 sur une vraie scène (TESTS §29) |
| P3 | Brick Wall : appareil en chevrons / à bâtons rompus pour les sols |
| P2 | NGon Fixer : aperçu avant conversion (faces colorées) |
| P2 | Smart Assign UDIM : option « un seul shader UDIM <UDIM> » en plus d'un shader par tuile |
| P3 | Presets JSON pour Anti-tiling, Light Scatter, Thumb Cam (même système que Wetness) |

### Idées de micro-gains (règle « gagner du temps »)
| Prio | Idée |
|---|---|
| P3 | Rendu de la sélection dans l'Arnold RenderView (aujourd'hui : Render View de Maya) |
| P2 | Path Mapper : règles par projet chargées automatiquement selon le dossier de la scène |
| P2 | Paramètres par projet : un JSON de nomenclature / hiérarchie à côté de la scène, chargé tout seul |
| P2 | Nomenclature : préfixes de type (GEO_, SH_) en plus des suffixes, pour les studios qui préfixent |
| P3 | Nomenclature des AOV, des light groups et des render layers |
| P2 | StandIn Tools : glisser-déposer de .ass sur la fenêtre = StandIns créés |
| P3 | Glisser une carte d'outil dans la liste d'étapes (le clic droit existe déjà) |
| P2 | Labo : compteur de lancements -> « candidat à l'entonnoir » |
| P2 | Assign+ : glisser des textures de l'explorateur sur la fenêtre ; pipette de shader |
| P3 | Labo : étape d'enchaînement « Script Labo » (script local, référencé par nom) |
| P3 | Dossiers récents aussi dans Shader Library et Path Mapper |

### Scripts / code
| Prio | Amélioration |
|---|---|
| P1 | Premier passage de test dans Maya 2022 (et 2025 pour PySide6) |
| P2 | Outils intégrés : helpers dupliqués -> `core/` |
| P2 | Thumb Cam : fusion des patchs v1.5 dans le code |
| P2 | Recharger ferme aussi les fenêtres `cmds` des outils intégrés |
| P2 | Tests automatiques dans `mayapy` sur la scène Crash Test (build + chaque outil en mode script) |

### Installation & pipeline
| Prio | Amélioration |
|---|---|
| P2 | Bouton « Vérifier les mises à jour » : compare `VERSION` local / dossier réseau du studio (**jamais internet**) |
| P3 | Installation par module Maya (`.mod`) pour les studios |

### Documentation
| Prio | Amélioration |
|---|---|
| P2 | GIF dans les fiches GitHub (docs/TOOLS.md) |
| P3 | Vidéo courte « Ingest d'un asset Sketchfab de A à Z » |

---

## Modèle d'itération (à copier en haut, sous la légende)

```
## Itération X.Y.Z - AAAA-MM-JJ : titre

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|

(puis mettre à jour le Backlog : retirer ce qui est fait, ajouter ce qui est découvert)
```
