# Journal de bord - Jerem Toolbox

Ce journal garde le **pourquoi** : décisions, état réel, ce qui reste à faire.
Le **quoi** par version est dans `CHANGELOG.md`, et l'origine de chaque outil dans
`docs/INVENTAIRE.md`.

Format : une entrée par session, la plus récente en haut.

---

## EN ATTENTE (à relire en premier après une coupure)

> Mémoire de travail qui survit aux coupures de session. Mise à jour à chaque itération.
> Dernière mise à jour : v0.38.0 (Grunge : displacement / normale qui coïncident, weathering ; v0.36.0 : fil animé dans Enchaînements, audit ; v0.35.0 : rapport Grunge pour itérer à distance ; v0.34.0 : Asset propre, Scene Doctor sur la sélection, Recettes ▾, fil animé du Labo ; v0.33.0 : Grunge v0.1 : « Damage Control » pour Arnold, paquet jerem_grunge, labos ; v0.32.0 : Fog 3D et Brume animés d'un coup, curseurs contrastés, Lumière de la scène, timeline fluide ; v0.31.1 : ré-audit Fog Card : tirage par chemin, sélection sans carte, plus rapide ; v0.31.0 : Fog Card : animer d'un coup les anciennes cartes, hasard + décalage, direction, conversion ; v0.30.0 : Fog 3D, démo Labo Brume 3D ; v0.29.0 : Fog Card ingéré et simplifié ; v0.28.0 : scène d'exemple Wetness ; v0.27.1 : ré-audit : Rapport plus robuste, curseurs Wetness / Thumb Cam ; v0.27.0 : Rapport de modifs, règles Render Layers, scripts dans Enchaînements, Breakup : masque + temps réel fiabilisé ; v0.26.1 : Breakup : réglage en direct par les branchements, erreurs affichées ; v0.26.0 : Breakup Edges : mix optionnel, preset surligné, un glissé = un Ctrl+Z ; v0.25.1 : exemple Breakup Edges ; v0.25.0 : Breakup Edges ; v0.24.0 : Render Layers simplifié, lu tel que Maya rend, APPLIQUER corrigé et vérifié ; v0.23.0 : passage Qt terminé : Organizer, Thumb Cam, Texture Builder, Material Unifier ; Crash Test dans Labo ; v0.22.0 : Render Passes lit et modifie TES render layers, clay, shadow catcher, sets ; v0.21.2 : licence MIT ; v0.21.1 : tailles Quick Sets / Model Check ; v0.21.0 : tes propres passes : nom + départ, générateurs ; outil Exemples ; v0.20.0 : Render Passes : atmosphère, AOV, StandIn, attrape-ombres, scène exemple ; v0.19.0 : coins harpés, Render Passes 🧪 ; v0.18.2 : ré-audit complet, test singe, Brick Wall sans crash ; v0.18.1 : Save +1 toutes conventions ; v0.18.0 : audit UI automatique, étagère 7 boutons, Brick Wall + Houdini), 2026-12-07.

### État
- Version **0.36.0** sur `main` (Jérémie crée les tags / releases ; la session ne peut pas pousser de tags).
- **43 outils (v0.21 : Exemples ; v0.19 : Render Passes 🧪 ; v0.18 : Brick Wall) + 21 actions rapides + 9 bascules de vue**, barre SETS (Quick Sets), 9 catégories : Scène & Clean, Set Dress,
  Shading, Modeling & UV, Lighting, Pipeline, Labo 🧪 (+ Favoris, Récents).
  v0.15 : la barre latérale affiche Accueil + 6 catégories (Labo rangé en bas de Pipeline) ; une seule
  barre d'actions épinglable (pins.py) ; pastille + fenêtre Santé (health.py).
- **Rien n'a encore tourné dans Maya** : Jérémie commence ses tests (docs/TESTS.md, sections 1 à 13,
  scène Pipeline > Crash Test, checklist « Test de la toolbox »). Tout reste 🧪 jusqu'à ses retours.

### Comment Jérémie installe (IMPORTANT, cause de 3 correctifs 0.8.1 -> 0.8.3)
- Il copie le CONTENU du zip PAR-DESSUS son dossier existant (lecteur réseau), puis glisse
  l'installeur dans le même Maya, sans le relancer.
- Règles qui en découlent (vérifiées par `dev/check.py`, ne jamais casser) :
  1. l'installeur s'appelle `INSTALL_JeremToolbox_X_Y_Z.py` et est RENOMMÉ à chaque version
     (`git mv`) : Maya réutilise un installeur glissé sous le même nom ;
  2. l'installeur oublie TOUJOURS la toolbox en mémoire, retire les autres dossiers de toolbox du
     sys.path et supprime les anciens installeurs de son dossier ;
  3. les boutons d'étagère (BOOTSTRAP, dans l'installeur et `core/shortcuts.py`) rechargent si la
     VERSION sur le disque diffère de celle en mémoire.
- Ne jamais écrire son chemin réseau ni de chemin studio dans le dépôt (public ; check.py bloque).

### Fondations à respecter (pour tout nouvel outil)
- `registry.py` (une entrée par outil, doc artiste) ; `ToolDialog` ; charte `docs/DESIGN.md`
  (un gros bouton par vue, français, kinds primary / flat / danger) vérifiée par check.py.
- Réglages génériques : `core/settings.py` (registre) + page Paramètres ; lire avec `settings.get`.
- Noms : `core/nomenclature.py` (défauts de Jérémie : `_grp _mesh _lgt _cam _loc _crv _jnt _SI _SH _SG`,
  `_MAT` etc. en variantes) : tout outil qui CRÉE / RENOMME / CONTRÔLE doit la suivre.
- Assignation de shader : toujours `core/shading.force_assign` (jamais `cmds.sets(..., forceElement)` nu).
- Un clic = un Ctrl+Z ; Python 3.7 (vermin) ; commit intermédiaire poussé dès que check.py est OK.
- À chaque version : AMELIORATIONS (itération + micro-gains + backlog), CHANGELOG, JOURNAL, VERSION,
  renommer l'installeur, gen_docs, check OK, push, zip (git archive) envoyé à Jérémie.

### En attente de Jérémie
- **0.38.2** : retour capture (« déjà 7 couches » sur un asset multi-shaders) : vitres sautées, question
  Remplacer / Ajouter, plus de recette à moitié posée. Viewport noir = nœuds Arnold non affichés (expliqué).
  TESTS §40.57-40.58.
- **0.38.1** : murs enduits ajoutés dans Exemples (demandé). TESTS §40.56.
- **0.38.0 Grunge : displacement / bump / normale qui coïncident + weathering** : pile displacement, normale lisse
  sous l'Enduit / la Mousse, chaîne de normales dans l'ordre des couches, hauteur sur les UV de l'artiste, Pente,
  SMT Intempéries, 2 exemples (tous les types de shader, intempéries). À confirmer EN PRIORITÉ : §40.51 (la normale
  lisse Ns se mélange bien avec la sortie d'un bump / aiNormalMap ; sinon passer à « N »), §40.52 (displacement
  qui suit la couleur). Pas encore de bascule de projection dans la fenêtre (valeur posée à l'ajout).
- **0.37.0 Grunge v0.2 (layers RGBA)** : piles aiLayerRgba / aiLayerFloat, cartes perso (N&B, texture, hauteur),
  couche Enduit (mélange par hauteur), banc « murs enduits ». À confirmer dans Maya EN PRIORITÉ : nom de la sortie
  d'aiLayerFloat et du mode multiply (Rapport Grunge, TESTS §40.49), puis le rendu du mur (§40.44). Décision prise
  contre la v0.1 (blendColors) sur demande explicite ; docs/GRUNGE.md §6 réécrit.
- **0.36.8 Grunge** : banc d'essai sol + cube (couches / matériaux / vierge), caméra par station. TESTS §40.41-40.43.
- **0.36.7 Wetness** : relief des flaques à cocher (sélection), aperçu du masque par le shader (le vieux souci « je
  ne vois pas le masque » depuis 0.12 : à confirmer enfin), aperçu Couleurs, 4 météos de plus (boutons), exemple
  avec relief au sol + occlusion « Contact au sol ». TESTS §40.37-40.40. Force du relief à calibrer.
- **0.36.6 Grunge** : salissure = texture x teinte (plus de noir plein), 3 variations de bruit (grand / moyen /
  petit). Couches posées avant : à retirer puis reposer. TESTS §40.35-40.36.
- **0.36.5 Grunge** : Retirer supprimait les nœuds partagés (corrigé, test). Crash Ctrl+Z : cause NON confirmée
  (piste IPR + nœuds recréés par l'annulation) : lui demander si l'IPR était ouverte, et le log de crash.
  Couche Crasse (occlusion) + préréglage « Sali (occlusion) ». TESTS §40.32-40.34. jerem_grunge/ modifié
  (maya_grunge, spec, fenetre) : prévenir la session Grunge si elle reprend.
- **0.36.4** : Asset propre « Tout dans un seul fichier » (disposition gardée, ensemble en 0,0,0). TESTS §40.31.
- **0.36.3** : Origine (« bouge le pivot et pas le mesh ») : cause SUPPOSÉE = translate verrouillé / refusé ; le
  nouveau code déverrouille, a une 2e méthode et vérifie, et dit la raison sinon -> s'il échoue encore, son message
  donne la vraie cause. Asset propre : rotation à garder par axe (X par défaut). Bouton Origine ajouté à sa barre.
  TESTS §40.28-40.30. Question ouverte : cocher X tout seul quand l'asset est à ±90 en X ?
- **0.36.2 Asset propre** : ne jamais écraser (Nom_2.ma), nom de fichier au choix (double-clic). Demandé par
  Jérémie (« deux assets peuvent s'écraser »). Le nom tapé n'est pas mémorisé d'une ouverture à l'autre :
  à proposer s'il le veut. TESTS §40.26-40.27.
- **Recette Asset propre sans dossier (branche `claude/export-asset-propre`, non publié)** : premier essai de
  Jérémie en v0.36.0 -> « arrêté : aucun dossier d'export ». Corrigé : sélecteur de dossiers puis mémorisé.
  Livré en 0.36.1 (prêt sur la branche) ; à confirmer dans Maya (TESTS §40.20-40.25). Puis « reclean tout, pas de problème
  sérieux » : passe ciblée perte de scène / Ctrl+Z / sélection vide / scriptJobs / fichiers ; 4 vrais défauts
  corrigés (Crash Test pouvait jeter la scène, Grunge bloc d'annulation, Smart Assign à vide, recettes à vide),
  jerem_grunge/fenetre.py touché (6 lignes, closeEvent) avec l'accord implicite de « reclean tout ».
  Puis « monte les checks récursifs avec un skill, constructif, qui souligne de vrais bugs » : dev/audit_code.py
  (règles tirées des bugs du jour, remède affiché, auto-test bon / mauvais) + skill audit-securite. Sa 1re passe
  a trouvé 2 labos Grunge qui jetaient la scène sans question ; mon correctif a créé un crash à l'annulation
  (grunge_perf), trouvé à la passe suivante -> règle PY2. TESTS §40.25.
- **Grunge v0.1 (🧪, v0.33)** : TESTS §39, puis Grunge > Rapport… (§41) : c'est CE zip qu'il renvoie à chaque itération. D'abord Labo > grunge_couches.py (IPR), puis grunge_perf.py : il
  doit ENVOYER LE TABLEAU des 5 temps (décide préparé vs rendu, et si l'OSL vaut le coup). Puis sur un vrai asset
  texturé. Attributs MtoA à confirmer (Diagnostic dans ⋯ si une couche reste invisible).
- **Nom de prod dans l'historique git** (commit 61cc7e9, une skill) : neutralisé dans le fichier ; réécrire
  l'historique seulement si Jérémie le demande (force-push sur main).
- Glass_ShopWindowSticker : 4 textures renommées, à rebrancher de son côté.

- **Asset propre + Scene Doctor sur la sélection + Recettes ▾ (v0.34, 🧪)** :
  Tests TESTS §40, en priorité : l'original ne bouge pas (§40.1), le .ma rouvert est posé en 0,0,0 à la bonne
  taille (§40.2), pas de « _JTBtmp » qui traîne (§40.6). Questions ouvertes : rotation annulée par défaut, ça lui
  va ? Nom de fichier avec ou sans suffixe (Rock_grp.ma / Rock.ma) ? Vignette Thumb Cam à côté ?
- **Fog Card / Fog 3D / Brume v0.29-0.32 (🧪)** : TESTS §35-38, en priorité : rendu batch de cartes allégées
  identique (§38.4), Reprendre mes fluides sur SON fog_procedural.ma (§38.5), ses anciennes cartes dans leur
  groupe + ANIMER + scrub (§37). Proposé, REFUSÉ pour l'instant (« on est déjà bien ») : case « Même vitesse
  quelle que soit la taille » (le contour vit en UV : carte 2x plus grande = contour 2x plus rapide en cm/s ;
  le bruit est en cm, lui ne dépend pas de la taille). À reproposer seulement s'il le remarque au rendu.
- **Brick Wall (v0.18-0.19)** : premier mur dans Maya (TESTS §23-24). Harpage fait ; prochaine étape à
  choisir : linteaux et arcs, ou rangs de chant ?
- **Breakup Edges v0.25-0.26 (🧪)** : sur un asset avec normal map (TESTS §30) ; le rendu ressemble-t-il à son
  fichier d'origine en « Moyen » ? Mix, preset surligné, un glissé = un Ctrl+Z (§30.7-30.9).
  Proposés, pas encore demandés : alerte shader partagé, aiNormalMap auto si texture en direct.
- **Render Layers v0.24 (🧪, remplace la v0.22 ci-dessous)** : ouvrir sur SA scène, comparer avec
  Render Setup (TESTS §29) ; si une case est fausse : ⋯ > Copier ce que l'outil lit.
- **Render Passes v0.22 (ancienne, dans ⋯)** : ouvrir l'outil sur SA scène (Render_FG / MG / BG...) : les cases
  sont-elles justes ? Sinon ⋯ > Copier le diagnostic et me coller le Script Editor. Puis un changement +
  APPLIQUER (collections JTB_).
- **v0.27 (🧪)** : Rapport de modifs sur deux versions de SA scène (TESTS §31 : mayapy trouvé ? temps ?) ;
  règles Render Layers (§32 : un objet ajouté après suit-il la règle ?) ; ses scripts dans Enchaînements (§33) ;
  Breakup : le texte « Sur … : relief … » bouge-t-il avec les curseurs ? Le masque s'affiche-t-il en IPR ?
- **Fenêtres portées en Qt v0.23 (🧪)** : Organizer, Thumb Cam, Texture Builder, Material Unifier
  (TESTS §28). Un souci : ⋯ > Ancienne fenêtre en attendant le correctif.
- **Render Passes (v0.19-0.20, 🧪)** : premier essai dans Maya avec `exemple/render_passes/` (TESTS §25).
  Les grandes inconnues : l'API renderSetup (AOV par layer) et le .ma écrit sans Maya. Veut-il une
  caméra par pass, ou une pass par lumière automatique ? Ses briques sculptées sont-elles couchées sur X ?
- **Aperçu interactif** publié en page privée claude.ai : https://claude.ai/artifact/7weCNEKiF5ANSzpxhB66ph
  (republier le même fichier de la session garde le lien).
- **Retours de test dans Maya** (priorité absolue -> versions 0.10.x de correction). Points fragiles
  annoncés : habillage des fenêtres cmds (boutons coupés ?), Grid Fill (flags selon version de Maya),
  sens de rotation UV Straighten, orientation de « Rendre la sélection », StandIn Tools (MtoA),
  Assign+ sur ses meshes `ChocolaterieBuilding_FakeInteriors_02_mesh2/4/5` -> HDRI2_SG : 0.10.0 a
  ÉCHOUÉ (SG hors renderPartition, warning sans erreur) ; 0.10.1 = escalade vérifiée, à reconfirmer.
- **Préfixes de nomenclature** (GEO_Rock, SH_Rock) : question posée, pas de réponse.
- **Calques au-dessus du time slider** (ne rien coder avant son choix). Barre = `workspaceControl`
  docké au TimeSlider. Pistes : 1. États (snapshots lights / visibilité) en crans, clic = rappel,
  maintien = A/B ; 2. Puces de groupes (afficher, solo, molette = intensité) ; 3. Variantes de set
  dress A / B / C ; 4. Contextes de travail ; 5. Historique par objet ; 6. Render layers en puces.
  Stockage : noeud network + JSON. Recommandé : 1 + 2.
- **Pluie 0.12.1/0.12.2** : confirmer : plus de fatal error en IPR, sélection gardée, et l'aperçu du
  masque visible (sinon : ce que dit la barre d'état / le Script Editor).

- **Roadmap UX** : phases 1 à 4 FAITES (v0.15 -> v0.17), tout 🧪. Attendre les retours (TESTS §20-22) ;
  ensuite : portage des 4 grosses fenêtres cmds, une par version. Aperçu interactif à jour :
  `docs/apercu_interface.html` (gen_docs le régénère ; `dev/capture_windows.py` refait les captures). L'UI/UX est au cœur
  de la toolbox (dit par Jérémie) : chaque itération passe par des captures relues.
- **Règle absolue : studio HORS LIGNE**, jamais de navigateur ni de réseau (check.py bloque).
- Pluie : quel aperçu montre les traînées sur les toits ? Agrandir le panneau des réglages de calque (AO) ?

### Entonnoir des anciens scripts (VALIDÉ, docs/INVENTAIRE.md § 4)
- Faits : Path Mapper (0.7), StandIn Tools (0.7), Brancher la sélection / Connect_textures (0.10,
  dans Assign+), Ingest par lot (absorbe jj_convert_FBX_ABC), « Tout le caché » (part de nb_cleanup).
- **Suivant : Decal Painter** (jj_place_decals, 795 l. : poser des decals en cliquant sur la surface).
- Puis greffes P2 (Combiner FAIT en 0.14) : renommer les file
  nodes d'après le fichier + indice pixels (nb_colorspace), fusion de tous les namespaces (nb_cleanup).
- Labo (fait 0.9) : Jérémie y dépose nb_camOverscan ; tension.osl va dans son dossier OSL.
- Écartés : vertex_move, jj_bottomPivot, jj_unparent ; v0.16 : Unit Converter, Ziva Mirror, Color Changer.
- En réserve (idée valable, déjà couverte) : Rename Shader (shader + SG au nom de l'objet, 1 clic) et
  Transfer Vertex Position (copier la forme entre 2 meshes de même topologie) : à faire seulement si
  Jérémie dit en avoir besoin souvent.

### Backlog notable (détail : docs/AMELIORATIONS.md)
- P3 : retirer le code des anciennes fenêtres cmds une fois les fenêtres Qt validées en studio.
- P2 : paramètres par projet (JSON à côté de la scène) ; préfixes de nomenclature.
- P2 : Assign+ glisser des textures de l'explorateur, pipette de shader ; Labo : compteur de lancements.
- P2 : tests automatiques dans mayapy sur la scène Crash Test.

---

## 2026-12-09 : v0.38.0, Grunge : displacement, bump et normale qui coïncident ; weathering

- Demande : « le mix de displacement et de bump avec la normale, que tout coïncide » + tests dans les exemples de
  tous les types de shader ; puis (en cours de route) un exemple weathering à masques basés sur la normale.
- Décisions : UN masque par couche pilote couleur, rugosité, métal, normale ET displacement (rien ne peut se
  décaler). La normale d'origine est EFFACÉE sous les couches qui couvrent (sinon la normal map des briques
  traverse l'enduit). Chaîne de normales reconstruite entière (ordre = emplacements) plutôt que recousue au cas
  par cas : plus simple à prouver. Displacement : pile séparée, créée seulement si le SG a un displacement.
- Audit pendant l'itération : (1) recoudre sur shader.normalCamera aurait écrasé le bump des flaques de Wetness
  posé au-dessus, voire fait une boucle -> notion de « bout » de chaîne, test dédié ; (2) projection auto en UV
  pour TOUTES les cartes aurait attaché une grunge map à la répétition de la texture de l'artiste -> seule la
  carte de hauteur suit ses UV.
- Testé hors Maya : test_grunge (graphe simulé) : même masque partout, ordre des normales après ▲ ▼, retrait =
  connexions exactes d'origine (normale + displacement), sans normale d'origine, bump étranger au-dessus,
  projections, 6 modes du banc dont « shaders » (pile displacement là où il faut, hauteur sur les UV des briques,
  normale d'origine retrouvée) ; sabotages (_rechainer, pile displacement, place2d, bout) tous vus. check.py OK.
- PAS testé : rendu réel (espace de Ns vs bump2d / aiNormalMap, niveau 0.95 vs aiDispZeroValue 0.5, aspect).

## 2026-12-08 : v0.36.0, fil animé dans Enchaînements + audit

- Le lancement d'une recette bloque Maya : pas d'animation pendant. Chaque étape allume sa borne par un
  repaint (le journal fait déjà processEvents) ; l'impulsion ne court qu'à la fin. Coût hors Maya ~0,7 ms / image.
- Audit (demandé) du code ajouté aujourd'hui : rien de bloquant. Corrigé : _compat du rapport créait / supprimait
  des nœuds dans l'historique d'annulation (désactivé le temps du test) ; fin() d'un lancement sans étape faite.
- Conseil donné : tester maintenant plutôt qu'auditer encore (le seul vrai inconnu = MtoA réel).

## 2026-12-08 : v0.35.0, rapport Grunge

- But : itérer sans être devant Maya. Le rapport dit en un envoi ce que je devinerais sinon : quels attributs
  MtoA existent vraiment (le risque n°1 de la v0.1), si le graphe posé correspond au plan (liens cassés), à quoi
  ressemble le rendu et combien il coûte, et ce que l'artiste en pense.
- Choix : rapport dans le dossier perso (jamais le réseau), noms de fichiers seulement, texte copié dans le
  presse-papiers (coller directement dans la conversation), zip pour les images. Chaque étape dans un essai :
  une erreur est écrite dans le rapport, pas d'arrêt.
- Corrigé en passant : noeuds_couche ne retrouvait que curv / creux parmi les nœuds partagés (sans effet sur
  les réglages, qui n'utilisent que ces deux-là, mais le rapport les aurait déclarés absents).
- Testé : tests purs + graphe simulé (couche saine, lien coupé), capture de la fenêtre. NON testé dans Maya
  (arnoldRender, renderWindowEditor -writeImage) : 🧪.

## 2026-12-08 : v0.34.0, Asset propre, Scene Doctor sur la sélection, Recettes ▾ (fusion de la branche claude/export-asset-propre)

- Fusion faite par la session principale (conflits seulement dans les docs : sections des deux côtés gardées,
  tests Asset propre renumérotés §40 car §39 = Grunge). Fichiers générés (apercu_interface, index) régénérés.
- Fil animé (demande : connecteurs lumineux « le plus lightweight possible », dans le Labo d'abord) :
  `ui/fil.py`. Décision : animer seulement APRÈS une action (le script Labo bloque Maya pendant qu'il tourne,
  une animation pendant serait figée de toute façon). Mesuré hors Maya : ~0,2 ms / image. À mesurer dans Maya :
  la ligne « [Fil animé] N images, x ms / image » du Script Editor (TESTS §40.15). 🧪

- Audit global demandé ensuite (détail : AMELIORATIONS). Trouvé et corrigé : l'ancien Export par Asset lançait
  Optimize Scene Size sur toute la scène à chaque export (shaders non assignés supprimés) et rendait les chemins
  absolus sans Ctrl+Z unique ; Shader Preview sans Ctrl+Z unique. Question laissée à Jérémie : Shader Preview
  colorise dès l'ouverture, on garde ?
- Demande « la recette accessible facilement pour batcher » : ajouté le menu Recettes ▾ dans la barre du haut
  et l'épingle de recette (pins « chain:<nom> »), plutôt qu'un bouton d'étagère par recette (l'étagère existait
  déjà, mais il faut quitter la toolbox des yeux). Ré-audit complet ensuite : rien de bloquant ; deux finitions
  dans Asset propre (pas de rafraîchissement au milieu d'un lot, message clair sur homonyme référencé).
- Question de Jérémie « ça supprime les namespaces ? » : oui pour les objets dès le départ ; ajouté pour les
  shaders / SG / file / place2d (renommés le temps de l'écriture, puis remis). Référencés : impossible (Maya).

- Demande : nettoyer seulement l'asset / le groupe cliqué, et une recette qui sort l'asset du décor en fichier
  propre (noms, nomenclature, pivot, origine, freeze), SANS bouger l'asset dans la scène.
- Coordination : une autre session prépare la 0.33.0 (Grunge) sur main. Ici : branche `claude/export-asset-propre`,
  ni VERSION ni installeur ni jerem_grunge/ touchés ; fusionnée ensuite en v0.34.0.
- Décision clé : travailler sur une COPIE (`duplicate` sans upstreamNodes : la copie garde les MÊMES shaders, donc
  pas de « Rock_SH1 » en double dans le fichier), sortie du groupe par `parent -w` (place et taille monde
  gardées : « export à la taille de la scène »), puis supprimée. Écarté : export puis réimport en namespace
  (le namespace finirait dans le fichier) ; bouger l'original puis le remettre (ce que fait l'ancien Export par
  Asset : c'est justement ce que Jérémie ne veut pas).
- Ce qui ne peut pas se faire sur la copie (noms de shaders, chemins de textures, nom de la racine quand
  l'original est à la racine de la scène sous le même nom) est fait sur la scène JUSTE avant l'écriture du
  fichier et défait juste après (finally, retrouvé par UUID). Puis vérification : matrices monde de l'original
  comparées, et le statut le dit.
- Rotation : « Remettre droit » coché par défaut (un asset tourné à 37° dans le décor ressort droit) ; l'échelle,
  elle, est gardée (sa demande : taille de la scène). À confirmer avec lui.
- Textures « relatives à côté du .ma » : pas possible proprement dans Maya (les relatifs partent du projet). Fait :
  copie dans <dossier>/textures + chemin absolu vers la copie.
- Enchaînements : la recette n'enchaîne PAS les étapes existantes freeze / pivot / origine : elles modifient
  l'original. Elle passe par une étape unique « Asset propre » dont les paramètres sont ces mêmes étapes
  (noms, nomenclature, pivot, origine, freeze, historique), appliquées à la copie.
- Scene Doctor : la case « sélection » existait mais décochée et pas pour les textures. Maintenant cochée par
  défaut (retenue), textures et nomenclature comprises, portée remise à zéro après chaque clic (elle pouvait
  rester active pour la Checklist). Model Check, Renamer, Noms propres : déjà « sélection sinon scène ».
- Testé : tests purs (check.py), mini-scène simulée `dev/sim_extract.py` (caisse dans un groupe déplacé et
  tournée, tonneau homonyme à la racine, asset dont le freeze échoue ; 2e passe sans nomenclature, pivot
  centre ; scène comparée avant / après : identique), fenêtre construite et photographiée hors Maya, vermin 3.7.
  NON testé : rien dans Maya (duplicate, parent -w, makeIdentity, exportSelected réels) : 🧪, TESTS §40.

## 2026-12-08 : v0.33.0, Grunge v0.1 (Damage Control version Arnold)

- Export Damage Control reçu (extraction Blender, 120 éléments) : analysé hors dépôt (notes dans le
  scratchpad, rien de commercial versionné). Leçon principale : une pré-passe géométrique (îlots, distances)
  rend le shader simple ; traduit par « Préparer l'asset » -> colorSet lu par aiUserDataColor.
- Décisions vs la proposition de docs/GRUNGE.md : blendColors au lieu d'aiLayerRgba (natif, recousable),
  pas de nœud contrôleur (état dans le graphe : tags + chaîne depuis baseColor), 4 fichiers plats.
  Outil en paquet séparé (`jerem_grunge`) à côté de la toolbox, comme demandé, mais réutilisant core / ui.
- Fenêtre : chevauchement trouvé à la capture (labels à hauteur variable + fit_height) ; réglé par une
  bibliothèque en une ligne défilante et des hauteurs fixes. Leçon écrite dans la skill ui-toolbox.
- Testé : dev/test_grunge.py (fonctions pures, îlots d'un cube = 6, distance au bord d'un plan, graphe
  simulé : ajout, chaîne, partage, réglage sans nouveau nœud, relecture, déplacement, retrait au milieu,
  tout retirer = shader exact, aperçu, max 7), check.py, vermin, capture Qt. NON testé dans Maya (🧪).
- Visualisation interactive du plan publiée en artifact (échantillon vivant, réseau, règles, roadmap).
- Demande annexe « export d'asset propre » confiée à une autre session (branche dédiée).

## 2026-12-07 : v0.32.0, Fog 3D / Brume animés d'un coup, timeline fluide

- Timeline : la grosse expression d'une carte (34 lignes) était évaluée à chaque image. Coupée par
  programme (_couper) en FIXE (alwaysEvaluate=False : seulement quand un réglage change) et TEMPS (9 lignes).
  Test : aucune ligne perdue, rien de « time » dans FIXE. Les cartes d'avant : alleger() (une seule
  expression -> deux), appelé par ANIMER et par ⋯ > Timeline plus fluide. À confirmer dans Maya (🧪) : le
  rendu batch tire bien l'expression FIXE (TESTS §38.4).
- Fog 3D : l'expression gagne Direction (X/Z de l'origine de texture) et Décalage ; assurer() met à niveau
  les fogs de la 0.30 et pose l'outil sur un fluide à toi (adopter : valeur à 1001 gardée, vitesse lue
  entre 1001 et 1193, clés supprimées).
- Lumière de la scène : attribut sceneLight branché sur le poids « base » (diffus) de l'aiStandardSurface :
  ciel, soleil et area light passent par là. La translucence et la lueur propre ne bougent pas.
- Curseurs : la feuille de style ne leur donnait rien (style Fusion, rainure invisible sur #2B2B2B).
- Anti-crash : boucles par objet dans try (convertir, adopter, animer_tout) : un verrou saute un objet.
- Testé : 17 + 15 cas sur mini-scène simulée, check.py, captures. NON testé dans Maya (🧪).

## 2026-12-07 : v0.31.1, ré-audit Fog Card

- Méthode : le code a tourné contre une mini-scène Maya simulée (hiérarchie, noms courts / longs comme cmds.ls,
  attributs, sélection) : 15 cas. Trouvés : tirage identique pour deux « fogCard1 » (le hasard partait du nom
  court) -> il part du nom unique ; une sélection sans carte retombait sur toute la scène -> rien + message ;
  @sur avait glissé de _read vers _cibles.
- Perf : la fenêtre relit la sélection à chaque clic ; on parcourait les descendants en Python (un appel par
  objet). Maintenant cmds.ls(dag=True) et une seule requête du marqueur.
- Le décalage (timeOffset) est une PHASE ajoutée au temps du flow et du bruit, pas des secondes : 0..10 suffit
  à désynchroniser.
- NON testé dans Maya (🧪).

## 2026-12-07 : v0.31.0, Fog Card : animer d'anciennes cartes

- Reconnaissance : même attribut marqueur que l'outil d'origine (fogCardTool), cherché dans la sélection et
  dans tous les descendants des groupes sélectionnés. Rien de sélectionné = toute la scène.
- Hasard : vitesse et décalage tirés d'un Random initialisé par crc32(nom court) ^ seed. Choix : stable par
  carte (relancer = même résultat, ajouter une carte ne bouscule pas les autres), seed pour un autre tirage.
  Le décalage passe par timeOffset (déjà dans le moteur d'origine).
- Direction : un angle stocké sur la carte (fogCardDirection) pilote detailDriftX/Y (16 cm/s à vitesse 1).
  Seul le bruit interne file ; la flowmap du contour reste sur place (sinon la forme glisserait hors carte).
- Conversion : même shader que CRÉER, taille déduite de la boîte, ombres coupées.
- Testé : fonctions pures (dérive, tirages, taille), fenêtre construite hors Maya, capture. NON testé dans
  Maya : reconnaissance des vieilles cartes, rendu des directions, conversion (🧪, TESTS §37).

## 2026-12-07 : v0.30.0, Fog 3D et Brume 3D

- Fog 3D : le .ma de Jérémie est un fluidShape SANS simulation (densityMethod Gradient), opacité texturée Perlin
  (fréquence 0.0015, 7 octaves, ratio 0.7, échelle 1/0.75/1), courbe d'opacité 3 points, biais -0.44,
  transparence 0.9972, step size Arnold 100, phase 0.3 ; textureOriginZ animé de 27.0195 (1001) à 27.13 (1193).
  Recréé par cmds avec ces valeurs exactes (noms courts du .ma, repli noms longs) ; l'animation passe en
  expression (même vitesse, image 1001 = valeur d'origine) pour marcher à toute plage d'images. Les 120 lignes
  « requires » studio du fichier ne sont PAS reprises (dépôt public).
- Brume 3D (Labo) : l'OSL sert à ce qu'il fait de mieux ici, une FORME de densité (domain warping) ; Arnold
  garde le raymarching, la lumière et les ombres (volume sur mesh, step size). Repli natif si MtoA ne compile
  pas le code. Qualité démo (1920x1080, AA 6), comme demandé.
- Testé : fonctions pures, fenêtres construites hors Maya, syntaxe Python 3.7. NON testé : rendu, compilation
  OSL, fluide dans Maya (🧪).

## 2026-12-07 : v0.29.0, Fog Card

- Demande : ingérer EasyFogMaya (Fog Card 1.7), puis le simplifier (quelques réglages, animation en un
  paramètre, éclairage ambiant, robuste en batch, ne jamais crasher).
- Décisions : moteur repris tel quel (le réseau avait été vérifié dans Maya 2026 en relisant le .ass) ; seule
  la fenêtre change. Vitesse 0.5 = les valeurs d'origine. Lumières dans la brume retirées (demande : vivre de
  l'ambiant). Textures EasyFog jamais dans le dépôt (pack Unreal) : dossier local mémorisé (même optionVar que
  l'outil d'origine : son réglage est repris) ; textures de secours générées en pur Python (PNG + zlib).
  Atmosphère de la démo 0.0005 (0.1 = mur blanc en cm, déjà noté dans son LISEZMOI).
- Testé : fonctions pures (check.py), textures de secours écrites et regardées, fenêtre construite et
  photographiée hors Maya. NON testé : rien dans Maya 2022 (🧪).

## 2026-12-07 : v0.28.0, scène d'exemple Wetness

- Demande : une scène d'exemple Wetness, un sol et un cube, avec une lumière propre.
- Décisions : sol sombre et rugueux (les flaques tranchent), cube clair (taches et coulures lisibles) ;
  ciel = de quoi refléter (sans lui l'eau mouillée paraît juste sombre) ; soleil à contre-jour pour faire
  briller le coat. Preset Averse pour que l'effet se voie tout de suite.
- Testé : pyflakes, check.py. NON testé : la construction dans Maya et le rendu (🧪).

## 2026-12-07 : v0.27.1, ré-audit

- Demande : « ré-audite tout, ça doit marcher », puis « le shader de Wetness est clean ? ».
- Fait : pyflakes (0 nom indéfini), relecture Maya des ajouts v0.25-0.27, API Render Setup vérifiée sur les stubs
  devkit 2022, noms d'attributs Arnold vérifiés sur le .ma de Jérémie (nom court snake_case = nom long camelCase),
  bout en bout du Maya de fond (faux mayapy : process lancé, userSetup coupé, JSON écrit, relu, comparé).
- Wetness : même famille de défauts que le Breakup corrigée (curseurs, annulation, erreurs muettes). Le réseau
  lui-même n'a pas changé depuis v0.13.3 ; les retours attendus de Jérémie (plus de fatal error en IPR, aperçu
  du masque) ne sont toujours pas arrivés : reste 🧪.
- NON testé : rien de tout cela dans Maya.

## 2026-12-07 : v0.27.0, recettes / scripts, Rapport de modifs, Render Layers par règles

- Demandes (un seul message) : recettes + « cooker » pour ses propres enchaînements de SCRIPTS ; rapports de modifs
  légers entre le fichier actuel et un fichier d'avant ; render layers pas assez procéduraux ; breakup pas temps
  réel ; puis « prévisualiser le masque sur le mesh ».
- Breakup : hypothèse forte = PySide2 (valueChanged de QDoubleSpinBox a une version texte) ou viewport (l'usure
  Arnold ne s'y voit JAMAIS). Parade double : slots qui relisent le widget + relecture des noeuds affichée, et
  boutons Voir en IPR / Voir le masque. Masque : aiFlat sur shadingEngine.aiSurfaceShader (le vrai shader n'est
  pas touché), ancien branchement mémorisé et remis.
- Enchaînements : l'éditeur existait (v0.6) ; ajouté ce qui manquait pour SES scripts. Décision sécurité : un
  script est un FICHIER, jamais du code dans le JSON ; à l'import, chaque script est signalé.
- Rapport : relevé par UUID (renommage / reparentage reconnus), fichier d'avant par mayapy (pas d'ouverture
  dans la session), contenu des références exclu des deux côtés. Pas de navigateur : HTML écrit dans _rapports.
- Render Layers : règle = collection à motif (JTB_R<nn><n|g|l|a>_<état>__...), ordre règles puis exceptions.
- Testé hors Maya : moteurs purs (check.py), fenêtres en PySide6 (captures), simulation d'état du breakup
  (ajout, glissé, saisie, mix, preset, masque on / off avec restauration). NON testé : tout ce qui touche
  Maya, mayapy, Render Setup (setPattern, setIncludeHierarchy), aiSurfaceShader. Tout 🧪 (TESTS §31-33).

## 2026-12-07 : v0.26.1, réglage en direct Breakup fiabilisé

- Retour : « ça n'actualise pas ma valeur, je dois recliquer AJOUTER ». Simulé hors Maya (mock à états :
  ajout, glissé, saisie, mix, preset) : le flux marche. Causes probables côté Maya : (1) shader dupliqué ou
  renommé, le réseau cherché par NOM (<shader>_brk_*) n'était pas trouvé : AJOUTER en recréait un ; (2) toute
  erreur était avalée sans message ; (3) sélection sans breakup : rien ne bougeait, sans le dire.
- Corrigé : find() suit les branchements depuis normalCamera (noms en secours) ; erreurs affichées ; message
  « pas encore de breakup ».
- NON testé dans Maya. Demandé à Jérémie : le texte de la barre d'état quand ça ne bouge pas.

## 2026-12-07 : v0.26.0, Breakup Edges : mix, preset surligné

- Demandes : un mix 0 à 1 optionnel pour réduire l'effet, et voir le preset du mesh sélectionné.
- Décisions : le mix multiplie bumpDepth et le rayon d'aiRoundCorners (les deux « forces » de l'effet) ; largeur,
  seuil, douceur, éclats n'y sont pas soumis (c'est la forme, pas la force). Les vraies valeurs sont gardées
  sur le bump (jtbDepth / jtbRound / jtbMix) pour que mix 0 ne les efface pas. Le preset est retrouvé en
  comparant les réglages relus (mix ignoré : Léger à 30 % reste Léger).
- Corrigés au passage (signalés à Jérémie) : un glissé = un Ctrl+Z ; un curseur ne recopie plus TOUS les
  réglages affichés sur tous les shaders sélectionnés.
- Testé hors Maya : spec / values_from_attrs / preset_of / changed_values (10 tests check.py), fenêtre
  construite en PySide6 (capture docs/img/fenetres/breakup_edges.png). NON testé : dans Maya (undoInfo
  openChunk depuis un signal Qt, rendu du mix en IPR) : 🧪, TESTS §30.7-30.9.

## 2026-12-07 : v0.25.1, exemple Breakup Edges

- **Demande :** un exemple comme sa scène, et un cube à côté.
- **Décision :** constructeur (toujours disponible, pas de .ma à maintenir) : bâtiment en 17 boîtes sur un seul
  shader (sa scène a 2 shapes sur le même SG), cube en lambert1 pour montrer le cas « pas de shader ».
- **Testé hors Maya :** check.py OK ; constructeur lancé avec un faux cmds enregistreur (2 shaders + 14 noeuds
  de breakup + ciel = 17 shadingNode, 14 branchements).
- **Non testé :** dans Maya (🧪).

## 2026-12-07 : v0.25.0, Breakup Edges

- **Demande :** décortiquer breakup_edges.ma et en faire un outil qui s'ajoute à un shader fait ou pas fait.
- **Décortiqué :** aiCurvature (r 5) + aiNoise (scale 0.15, distortion 1.46, monde) [+ aiNoise 0.05, couche
  désactivée] -> aiLayerRgba (opération 23 sur les couches 2-3, reprise telle quelle) -> aiRange 0.2-0.8 -> 0.5-0
  smoothstep -> bump2d (0.4) ; aiRoundCorners (r 1, self_only) en normalCamera du bump ; bump -> shader.
- **Décisions :** valeurs du fichier = préréglage « Moyen » ; curseurs traduits (taille des éclats = 1 / scale,
  seuil / douceur = centre / écart du range) ; normale existante passée dans aiRoundCorners.normal (repli :
  directement dans le bump) ; noeuds marqués jtbBreakup, source d'origine gardée sur le bump. Le .ma n'est pas
  copié dans le dépôt (chemin OCIO studio dedans).
- **Testé hors Maya :** 12 tests (valeurs du fichier, aller-retour des 3 préréglages), check.py OK, capture.
- **Non testé :** dans Maya / Arnold (TESTS §30, 🧪), notamment l'attribut `normal` d'aiRoundCorners.

## 2026-12-07 : v0.24.0, Render Layers simplifié

- **Demande :** « les render layers c'est un peu brouillon, tout ne marche pas très bien » ; cochés : layers mal
  lus, APPLIQUER casse, interface confuse ; choix : simplifier. Et : FG / MG / BG ne sont pas des défauts, il crée
  les layers qu'il veut (confirmé : l'outil n'en impose aucun ; c'étaient les noms de sa capture, utilisés en test).
- **Causes trouvées :**
  - APPLIQUER : `sel.staticSelection.set(...)` n'existe pas (devkit 2022 : `StaticSelection.add`) ;
    l'AttributeError faisait retomber sur `setPattern` avec des noms courts.
  - Lecture : l'outil interprétait les collections (expressions, filtres, overrides) au lieu de lire le résultat.
- **Décisions :**
  - Lire le résultat : `switchToLayer` sur chaque layer, membres par `editRenderLayerMembers` du layer legacy
    courant, getAttr des valeurs appliquées, shader par le SG connecté ; undo coupé pendant la lecture ; retour au
    layer de départ dans un finally.
  - Écrire simple : une collection JTB_<état>__<objet> par objet, avec ensemble COMPLET d'overrides (pas de
    dépendance à ce qu'il y avait avant), toutes les JTB_ du layer refaites du groupe vers l'enfant.
  - Vérifier : relecture après APPLIQUER, comparaison case par case.
  - Interface : un tableau, une barre, un bouton ; sets, passes générées, AOV et atmosphère retirés de cette
    version (restent dans l'ancienne, ⋯) pour revenir si besoin, un par un.
- **Testé hors Maya :** 22 tests purs, check.py OK (fenêtre, audit, singe), capture relue.
- **Non testé :** tout ce qui touche Render Setup réel (TESTS §29, 🧪).

## 2026-12-07 : v0.23.0, passage Qt terminé

- **Demande :** « finis le passage Qt, tous les outils bien rangés et/ou dans le Labo », puis « go fais le
  passage Qt maintenant ».
- **Décisions :**
  - Règle v0.16 gardée : moteur inchangé, fenêtre Qt au gabarit, ancienne fenêtre dans ⋯.
  - Organizer et Thumb Cam lisaient leurs contrôles cmds par clé : un crochet `QT` branche les widgets Qt
    sur ces mêmes lectures (`_ui`, `_log`, `_opt`...), sans toucher au reste du moteur.
  - Texture Builder et Material Unifier avaient la fenêtre dans `launch()` / `main()` : nouvelle fenêtre
    qui appelle directement `scan_textures / preview_matching / run` et
    `build_sanitize_plan / run_sanitize / build_plan / run_build` (fonction `analyse()` ajoutée).
  - Les `print` des moteurs sont recopiés dans la fenêtre (`widgets.run_logged`), la console garde tout.
  - Rangement : Crash Test va dans Labo ; le reste des catégories est cohérent (rien d'autre déplacé).
- **Testé hors Maya :** check.py OK (fenêtres construites, audit UI, test singe : il a trouvé un crochet
  Thumb Cam resté branché sur une fenêtre détruite, corrigé), vermin 3.7, captures relues (journal trop
  haut dans Texture Builder et carré de couleur invisible dans Thumb Cam, corrigés).
- **Non testé :** les 4 fenêtres dans Maya (TESTS §28, 🧪).

## 2026-12-07 : v0.22.0, Render Passes lit et modifie TES render layers

- **Demande :** captures de son Render Setup ; « rien ne s'affichait » ; lire nickel ses layers, clay et
  shadow catcher en préréglages, sets rapides, interface et Render Setup corrélés, vrai rework coloré.
- **Pourquoi rien ne s'affichait :** l'outil ne montrait que son propre tableau ; l'import était caché dans
  ⋯ et ne lisait que la sélection statique des collections (pas les expressions, ni les sous-collections
  shapes, ni les overrides visibility / castsShadows / aiExposure, ni les réglages de rendu).
- **Décisions :**
  - Deux étages : `render_layers_read.snapshot()` (Maya, ne modifie rien) puis `read()` pur et testé sur un
    Render Setup qui imite le sien (`demo_snapshot`).
  - API vérifiée sur les stubs du devkit Maya 2022 (dépôt public GitHub ; help.autodesk.com n'est pas
    joignable depuis la session) : Selector.names(), RenderLayer.getMembers() (vérité de Maya, solo et
    collections off compris), Collection.getChildren(), AbsOverride.getAttrValue(), ShaderOverride =
    ConnectionOverride (source lue sur .attrValue), detachCollection + collection.delete.
  - Corrélé dans les deux sens comme il le demande, mais sans jamais réécrire SES collections : collections
    JTB_<état> ajoutées à la fin (la dernière gagne), refaites à chaque APPLIQUER, état de base lu sans elles.
  - Les passes rp_ restent pour les passes générées (Modèles) ; « + Layer » crée un layer à son nom.
- **Testé hors Maya :** check.py (25 nouveaux tests), audit UI 0 erreur, singe 553 clics 0 bug, captures
  relues (pastilles fantômes trouvées et corrigées).
- **Non testé :** tout ce qui touche Render Setup réel (TESTS §27, 🧪).

## 2026-12-07 : v0.21.2, licence MIT

- Jérémie choisit MIT après l'explication MIT / tous droits réservés. Titulaire : jeremthings (pseudo
  GitHub, pas d'e-mail ni de nom complet dans le dépôt public). modelChecker (MIT) reste compatible.

## 2026-12-07 : v0.21.1, tailles de fenêtre

- Quick Sets et Model Check s'ouvraient à moitié vides (audit C4) : hauteurs réduites, mesurées sur la
  capture. Audit UI : 4 avertissements restants, tous voulus ou mineurs.
- Licence : question posée, pas encore de réponse ; aucun fichier ajouté.

## 2026-12-07 : v0.21.0, tes propres passes + outil Exemples

- **Demande :** charger les exemples depuis la toolbox ; ne pas être enfermé dans des passes toutes
  faites (« je fais ma popote ») : créer les siennes, plus facilement.
- **Décisions :**
  - Le geste principal devient : sélection, nom, départ, Créer. Les préréglages restent, rangés dans
    « Modèles » comme points de départ.
  - Le nom est deviné depuis la sélection (pas imposé) ; une sélection dans un groupe compte pour le
    groupe, puisque Jérémie range par dossiers.
  - Les lumières restent allumées par défaut dans une nouvelle pass (sauf départ vide) : la pass noire
    est le piège n° 1.
  - Exemples = un outil à part (Pipeline) : chaque carte dit le pourquoi, la démarche, et ouvre l'outil.
    Ouvrir une scène demande toujours d'enregistrer avant.
- **Testé hors Maya :** check.py (11 nouveaux tests), audit UI à 0 erreur sur 35 fenêtres, singe à
  548 clics et 0 bug, captures relues (tableau vide guidé, 3 passes faites main, fenêtre Exemples).
- **Non testé :** ouverture des scènes d'exemple dans Maya, Render Setup réel (TESTS §26, 🧪).

## 2026-12-07 : v0.20.0, Render Passes : tous les cas Arnold + scène d'exemple

- **Demande :**
  - atmosphère et AOV par pass ;
  - StandIn en matte (override) ;
  - pouvoir tester tous les cas, simples, standards et complexes ;
  - une scène .ma d'exemple.
- **Décisions :**
  - Atmosphère et motion blur passent par les « feature overrides » d'Arnold (`ignoreAtmosphere`,
    `ignoreMotionBlur`), en override dans le layer. On ne débranche pas l'atmosphère : un override de
    connexion est fragile dans Render Setup.
  - AOV : collection AOV du layer (`AOVChildCollection`), avec un repli sur un override d'`enabled`.
    Liste vide = beauty seule ; None = on ne touche pas.
  - StandIn : `overrideMatte` / `overrideShaders` sont posés en plus. Un override est sauté s'il
    n'existe sur aucune shape, ce qui évite une erreur sur les meshes.
  - Nouvel état Attrape-ombres (aiShadowMatte), sinon une passe d'ombres est impossible.
- **Scène d'exemple :** générée par `dev/gen_exemple_ma.py` à partir de `example_model()`, donc le même
  tableau que l'outil.
  - Ma seule garantie est sa forme (lint) : je ne peux pas ouvrir Maya ici.
  - Parade : `build_example_scene()` (⋯) construit la même scène avec cmds.
- **Testé hors Maya :**
  - check.py : 12 nouveaux tests et le lint du .ma ;
  - audit UI à 0 erreur, singe à 518 clics ;
  - captures envoyées à Jérémie (tableau à 9 passes, dialogue AOV).
- **Non testé :** l'ouverture du .ma, l'API renderSetup et MtoA, les rendus (TESTS §25, 🧪).

## 2026-12-07 : v0.19.0, coins harpés, problèmes de scène, Render Passes 🧪

- **Demandes :** harpage des coins + « problèmes de scène » + préventions ; puis une interface plus
  simple pour les render layers, expérimentale, « un peu comme les passes de Karma ».
- **Harpage, décision de conception :**
  - calcul 100 % pur, avec deux plans par mur (avant et arrière du corps de briques) ;
  - le mur qui « court » va jusqu'au plan le plus loin de l'autre, et l'autre s'arrête contre lui,
    joint compris ; les rôles s'inversent un rang sur deux ;
  - la même formule couvre les coins sortants, rentrants, aboutés ou croisés ;
  - les murs reliés partagent le pas de rang de celui qui est le plus bas.
- **Problèmes de scène trouvés en relisant :**
  - un groupe devenait une seule boîte ;
  - un mur tourné puis freezé sortait de travers ;
  - une façade subdivisée avait des coutures.

  Tous corrigés et testés hors Maya.
- **Préventions :** l'ancien tableau de risques était en retard sur le code. MLdeleteUnused, copies ->
  instances, noms en double, Recharger et unités Wetness étaient déjà traités. Rien à refaire.
- **Render Passes, décisions :**
  - le tableau est la source de vérité, enregistré dans la scène (nœud network) ;
  - APPLIQUER fabrique les layers `rp_` et ne touche jamais aux autres ;
  - 4 états seulement, pour rester lisible : Visible, Matte, Ombres seules, Absent ;
  - une lumière n'a que 2 états : allumée ou éteinte ;
  - pas de copie d'interface Houdini : seule l'idée « passes = tableau d'états » est reprise.
- **Testé hors Maya :**
  - check.py : coins sans croisement sur 5 appareils, modèle des passes ;
  - audit UI à 0 erreur, singe à 516 clics, 21 actions sur un tableau rempli ;
  - capture de la fenêtre envoyée à Jérémie.
- **Non testé :** l'API renderSetup de Maya 2022 et l'annulation des layers (🧪, TESTS §24).

## 2026-12-07 : v0.18.2, ré-audit complet, Brick Wall sans crash

- **Demandes :** « c'est un bouton dans Maya, ça fait les briques et ça ajuste sans crash ? » puis
  « ré-audite toute la toolbox ».
- **Relecture de Brick Wall, 3 vrais bugs trouvés avant Maya :**
  - le mesh créé par `MFnMesh` n'était pas annulé par Ctrl+Z (il est désormais créé sous un transform
    `cmds.createNode`, passé en parent) ;
  - en mode faces, la maison entière était cachée ;
  - 🎲 Nouveau tirage sur un mur fait de faces ne retrouvait pas les faces (sélection mémorisée sur le
    groupe).
- **Décision :** les faces gardent leur objet visible (il fait le mortier), les briques sortent de 4 mm.
- **Garde-fou mur géant :** estimation avant construction, question au-delà de 150 000 briques. Toute
  exception est attrapée et affichée dans la barre, et le traceback part dans le Script Editor.
- **Test singe (`dev/monkey_ui.py`) :** 501 clics sur toutes les fenêtres. Il a trouvé :
  - « Ouvrir le dossier » qui pouvait lever une erreur (3 copies du code, réunies en `workflow.open_path`) ;
  - un index fragile dans Scene Setup.

  Il tourne maintenant dans check.py.
- **pyflakes :** imports morts retirés. Restent du code mort hérité, sans risque (thumb_cam `_cm_aces`
  redéfini, roughness_gamma).
- **Testé hors Maya :** check.py, audit UI (0 erreur), singe (0 bug), vermin.
- **Non testé :** tout dans Maya (🧪), surtout `MFnMesh.create(parent=)` et l'annulation (TESTS 23.2, 23.12 à 23.14).

## 2026-12-07 : v0.18.1, Save +1 toutes conventions

- **Question de Jérémie :** Save +1 reconnaît-il 0001, v0001, 001 ?
- **Réponse honnête :** non, seulement `_vNNN` en fin de nom. `shot_0001` aurait donné `shot_0001_v001`.
- **Nouveau `split_version` :**
  - la dernière `vNNN` délimitée, n'importe où dans le nom ;
  - sinon, des chiffres seuls en fin de nom après un séparateur ;
  - sinon, `_v001`.
- **Décision :** des chiffres collés au nom (`level2`) ne sont pas une version, pour ne pas abîmer un nom
  d'asset.
- **Testé :** 12 cas dans check.py. **Non testé :** la sauvegarde réelle dans Maya (🧪).
- Journal des améliorations publié en page lisible, mode nuit :
  https://claude.ai/artifact/FdhQxudPEARRRxzgDNJEPv

## 2026-12-07 : v0.18.0, audit UI automatique, étagère, Brick Wall

**Demandes :** « ré-analyse tout (paddings, boutons) », « audits à la chaîne », « boutons d'étagère ou
outils décomposés ? », « mur de briques réaliste, layout Maya puis Houdini » (avec des captures d'un
script de variantes de briques), « l'app interactive, on peut l'ouvrir ici ? ».

**Décisions**
- **Audit.** L'audit à l'œil sur les 32 captures avait trouvé 2 défauts. L'audit automatique
  (`dev/audit_ui.py`) en a trouvé beaucoup plus. Les deux bugs les plus graves étaient invisibles sur
  les captures :
  - Entrée dans un champ ouvrait l'aide : le QDialog clique son premier bouton « auto-default », le « ? »
    de l'en-tête ;
  - les cartes rognaient leur description depuis longtemps.

  Il est branché sur check.py en mode « erreurs seulement » : une régression bloque le commit.
  Les avertissements restent informatifs.
- **Fiabilité des détecteurs.** Chacun a été vérifié sur une fenêtre volontairement cassée (texte
  coupé, champ écrasé, 2 gros boutons, anglais, en-tête coupé…) : un audit qui ne trouve rien ne prouve
  rien tant qu'on n'a pas vu ses détecteurs se déclencher.
- **Étagère.** Plus de boutons, mais pas de décomposition des outils : on garde 2 portes d'entrée et
  5 outils quotidiens. Les gestes d'un clic restent dans la barre d'épingles. Raisonnement complet
  dans AMELIORATIONS 0.18.0.
- **Brick Wall : géométrie.**
  - Tout le calcul est pur (appareils, coupes, chanfrein, quaternions) et testé hors Maya.
  - Le mesh est créé d'un coup par `maya.api.OpenMaya.MFnMesh.create`, sans des milliers de
    polyCube : 36 000 polygones préparés en 0,14 s hors Maya.
  - Le pignon était d'abord « en escalier » (brique gardée si son centre est dans la face). Il est
    maintenant taillé rang par rang au contour, en gardant le calepinage aligné.
- **Brick Wall : l'idée de ton script.**
  - Repris : variantes au hasard, mise à l'échelle par boîte englobante, retournement à 180°.
  - Écrit à neuf : on n'en copie pas une ligne (licence inconnue).
  - Retournement avant / arrière désactivé par défaut : il montre la face arrière d'une brique
    sculptée d'un seul côté.
- **Houdini.** Le format d'échange est un JSON de points, et non un Alembic : lisible, minuscule, sans
  plugin. Copy to Points lit directement `orient` et `v@scale`.

**Testé (hors Maya)**
- check.py OK, avec :
  - 19 assertions Brick Wall (5 appareils × 4 rangs, maillages fermés et orientés, tirage
    reproductible, pignon, unités, quaternion) ;
  - l'audit UI à 0 erreur.
- vermin 3.7 OK.
- Rendu 2D des 5 appareils et du pignon : vérifié à l'œil.

**Non testé** : tout ce qui touche Maya (MFnMesh, color set, instances, polySoftEdge, étagère) et
Houdini (Python SOP). Statut 🧪.

## 2026-12-07 : v0.17.0, phase 4 + aperçu interactif

**Demande** : phase 4 + micro-gains (« on charbonne l'UX ») ; question « ça va pas peser des giga ? » ;
puis « l'interface en interactif avec les hovers ».

**Décisions**
- Compteur : une ligne par outil (nombre + dernier jour), pas un journal de clics -> taille bornée (~4 Ko
  testé dans check.py avec 61 outils à 99 999 lancements). Écrit par `launcher.run_tool` (barre, cartes,
  étagères, raccourcis passent tous par là). Toute erreur est avalée : un compteur n'empêche jamais un outil.
- Rangement plutôt que suppression : « Rarement utilisés » replié EN BAS de la catégorie (le « ⋯ » de la
  roadmap aurait caché des outils derrière un menu de plus). Rien le 1er mois (sinon tout dormirait à
  l'installation) ; favoris et épingles jamais rangés.
- Suggestions d'épingles : seuil 5, 3 au plus, ✕ définitif (prefs `usage_dismissed`).
- Recherche : une seule fonction `registry.search` pour l'affichage ET Entrée (avant, deux recherches
  différentes : Entrée pouvait ouvrir autre chose que le premier affiché). Jargon d'artiste env dans
  `registry.JARGON`, séparé des mots-clés techniques.
- Aperçu interactif : HTML généré depuis le registre + style.C + vraies captures (capture_windows.py), donc
  il ne ment pas sur l'interface ; hors ligne (studio), aucune ressource externe ; version dépôt en chemins
  relatifs (100 Ko), version autonome (images embarquées, ~4 Mo) pour l'envoi.

**Testé** : check.py OK (tests usage / jargon / classement) ; vermin 3.7 ; aperçu piloté dans Chromium
(survol -> aide + GIF, menus, clic droit, clic molette = épingle, recherche « reste gris » + Entrée ->
Assign+, 0 erreur console) et captures relues. **Pas testé dans Maya** : rangement réel à 30 jours,
suggestions, « ⋯• », sourceimages : 🧪 -> TESTS §22.

---

## 2026-12-07 : v0.16.0, phase 3 de la feuille de route UX

**Demande** : « go fais la phase 3 complète » ; puis 5 scripts à trier ; puis la liste des micro-gains de la 0.14.

**Décisions**
- Gabarit : la question vient d'un dictionnaire `registry.QUESTIONS` (et pas d'un champ Tool) pour ne
  toucher à aucune des 40 entrées ; le résumé reste en infobulle. « ⋯ » est créé par ToolDialog et caché
  tant qu'il est vide : les outils sans réglage rare ne changent pas.
- Assign+ porte unique : plutôt que réécrire Smart Assign et la Shader Library, leurs fenêtres sont
  intégrées telles quelles (`ToolDialog(embedded=True)`) dans des onglets construits au premier clic.
  Zéro duplication ; les deux outils restent lançables seuls (ids, étagères, épingles, enchaînements).
  Leurs cartes sont retirées de la page Shading (`registry.INSIDE`), pas du registre.
- Portage Qt : 8 fenêtres. Règle suivie : le MOTEUR ne bouge pas (seules quelques fonctions renvoient
  maintenant un compte ou un texte au lieu d'écrire dans un contrôle cmds), l'ancienne fenêtre reste
  appelable (`launch_cmds`, `show_ui`, `main`, `show_cmds`). Retour arrière = une ligne dans le registre.
- Deux comportements changés exprès, pour la règle « un clic = un Ctrl+Z » : Group per Asset (n'avait
  AUCUN undo chunk) et le curseur de Roughness Gamma (un chunk par pas de curseur).
- Les 4 grosses fenêtres (1 400 à 3 200 lignes, 30 à 80 contrôles lus dans un dict global) restent en
  cmds habillées : un portage à l'aveugle risquait de casser des outils de production qui marchent.
- Scripts reçus (licence non précisée) : rien retenu, voir AMELIORATIONS 0.16 « Tri ».
- Micro-gains 0.14 : 2 existaient déjà (Model Check relancé après Corriger, Entrée dans la recherche) ;
  faits : clic molette = épingler, Combiner « pivot du 1er » (réglage Paramètres > Gestes rapides).

**Testé (hors Maya, PySide6 offscreen + fake_maya)** : check.py OK (les 3 onglets d'Assign+ se
construisent, chaque fenêtre portée se construit, question présente pour les 40 outils) ; vermin 3.7 ;
captures relues : Assign+ (3 onglets), Model Check, Color Tags, Asset Layout, Roughness Gamma, Shader
Preview, Group per Asset, Light Scatter, TX Converter, Export par Asset.
**Pas testé** : tout ce qui touche la scène (aucun Maya ici) : assignations, scatter, conversion maketx,
export .ma, couleurs outliner, clic molette réel. Tout est 🧪 -> TESTS §21.

---

## 2026-12-07 : v0.15.1, lisibilité grâce aux skills apportés

**Question.** « Possible d'améliorer l'interface ou les icônes avec ces skills ? » Jérémie a
apporté deux skills : palette de couleurs et favicon.

**Ce qui s'applique (et a été fait).**
- La **formule de contraste WCAG** du skill palette : les textes discrets étaient à 2.5-3.3:1, le
  texte blanc du gros bouton à 2.3:1 et le rouge à 3.5:1 sur les cartes. Tout est maintenant à
  4.5:1 ou plus, et `check.py` le garantit.
- La règle « **tester à 16×16, simplifier** » du skill favicon : un rendu à taille réelle a montré
  3 icônes trop chargées, qui sont simplifiées.

**Ce qui ne s'applique pas** : Tailwind, les fichiers .ico, le manifest, l'icône iOS et les
vérificateurs en ligne. C'est du web, et le studio est hors ligne.

**Testé.** `check.py` est OK (nouveau test de contraste). Les captures ont été relues avant /
après.
`dev/ui_preview.py` plantait parfois à la sortie (segfault de PySide6 hors écran pendant le
démontage). C'était déjà le cas en v0.14, vérifié sur l'ancien commit. Les captures étaient
pourtant écrites. Le script de dev sort maintenant directement ; la toolbox n'est pas concernée.

**Non testé (🧪).** Le rendu des couleurs dans Maya (le thème de Maya peut influer sur certains
widgets).

---

## 2026-12-07 : v0.15.0, feuille de route UX phases 1 et 2

**Demande.** « Fais la phase 1 et 2 de la roadmap, bien par rapport à mon workflow ; ne touche rien au
studio, tout en local ; rien de dingue. » Puis : « l'UI UX est au cœur de ce tool ».

**Décisions (prudentes).**
- **Rien n'est supprimé, tout est rangé.** Les boutons des 3 bandeaux sont tous dans Maya ▾, Vue ▾ et
  Plus ▾. Les ids d'outils, les enchaînements et les étagères ne changent pas.
- **Épingles par défaut** = les gestes de set dress / shading : Save +1, Snapshot, History, Freeze,
  Pivot bas, Grouper, Isoler.
  - Doctor sort de la barre : la pastille Santé le remplace.
  - Piv. centre, Origine et Noms passent dans Plus ▾ ; chacun s'épingle en un clic.
- **Hub Santé avec des portes, pas des onglets.** Emboîter les trois fenêtres aurait touché à leur
  code ; chacune garde sa fenêtre.
- **La pastille ne lance que 8 contrôles rapides**, avec un budget d'une seconde en automatique. Elle
  se recalcule par scriptJobs (ouverture, sauvegarde, nouvelle scène), tués à la fermeture. Un
  réglage permet de la couper.
- **Tout est local** : préférences Maya du poste (optionVar), aucun fichier, aucun réseau. `check.py`
  bloque toujours le réseau.
- **Anciens ids redirigés** : favorites et recent vers Accueil, labo vers pipeline. La 2e icône
  d'étagère marche toujours.

**Testé (hors Maya).**
- `check.py` est OK, avec les nouveaux tests purs pour les épingles, le scan Santé et les alias.
- Les captures PySide6 ont été relues : Accueil avec favoris et récents, Pipeline + Labo, fenêtre
  Santé avec résultats.
- Trois défauts corrigés grâce aux captures :
  - le « & » de « Scène & Clean » était mangé (mnémonique Qt) ;
  - les cartes compactes débordaient en largeur ;
  - la pastille seule (« ✖ 2 ») n'était pas lisible : elle dit maintenant « Santé ✖ 2 ».
- vermin 3.7 est OK.
- **Passe lisibilité** (« les paddings, les logos parlants, des barres de chargement ») :
  - une planche des 100 icônes a été relue ; 6 sont redessinées ;
  - les marges suivent maintenant une échelle commune ;
  - `ToolDialog.loading(i, n, texte)` sert à toutes les fenêtres, et sa capture a été relue.

**Non testé (🧪).** Dans Maya :
- l'affichage de la barre de chargement pendant un vrai calcul (processEvents) ;
- les scriptJobs ;
- la pastille sur une vraie scène lourde ;
- le menu instantané des QToolButton dans un panneau docké ;
- les épingles gardées après un redémarrage de Maya.

---

## 2026-12-07 : v0.14.0, sanity check « nickel chrome », doc hors ligne, Combiner

**Demandes.** Jérémie a apporté le script « Check Asset v1.2.1 » et demandé :
- un sanity check complet ;
- une interface « neat » ;
- une feuille de route « trop de boutons » ;
- aucune ouverture de Chrome (pas d'internet au studio) ;
- puis le « Smart Combine » (une image seulement) ;
- et de tenir à jour le tableau des améliorations.

**Décisions.**
- **Check Asset : licence inconnue.** Seules les idées de contrôles ont été reprises. Aucun code
  n'a été copié, et l'origine le note dans le registre.
- **Model Check** est refait autour du résultat :
  - un verdict, des cartes, Voir / Corriger ;
  - les réglages sont passés dans « ⋯ », et l'arbre de configuration est une page à part.
- **Corriger le sûr** ne répare que ce qui ne change rien de visible : nodes inconnus, shapes
  orphelines, noms de shapes, groupes vides.
- **Combiner** est écrit de zéro d'après l'image : polyUnite, puis suppression de l'historique et
  des transforms vidés, reparentage sous le parent du premier sélectionné, nom du premier, et
  shape renommée. Il va dans le menu ⋯ de la barre (pas de bouton de plus, vu la demande « trop
  de boutons ») et devient aussi une étape d'enchaînement.
- **Doc** : un lecteur QTextBrowser + setMarkdown dans Maya ; `webbrowser` est supprimé.
  `check.py` interdit maintenant tout accès navigateur ou réseau dans le paquet.
- **Roadmap UX** : seule la phase 0 est faite. Les phases 1 et 2 attendent la validation de
  Jérémie, parce qu'elles déplacent des boutons qu'il connaît.

**Testé.**
- `check.py` est OK : profil sanity, `safe_fixable`, `combine_plan`, garde-fou hors ligne, et
  construction de toutes les fenêtres Qt.
- La capture de Model Check (`ui_preview.py model_check`, PySide6 offscreen) a été relue. Le
  vidage de la liste plantait sur un élément sans widget ; c'est corrigé.
- vermin 3.7 est OK.
- Le lecteur de doc a été testé hors Maya (PySide6) : la page TOOLS s'affichait tronquée, parce que le Markdown de Qt avale le texte sur le HTML mêlé (`<a id>`, `<sub>`, `<nom>`). Ces balises sont maintenant retirées ou échappées, et la page complète a été vérifiée sur une capture. Les liens du sommaire (#ancre) peuvent ne pas défiler : la recherche dans la page les remplace.

**Non testé (🧪).** Rien n'a tourné dans Maya :
- les 11 contrôles de scène ;
- Combiner : polyUnite, reparentage, shaders par face ;
- le lecteur de doc dans Maya 2022 (setMarkdown demande Qt 5.14 et Maya 2022 a Qt 5.15 :
  normalement OK ; sinon il retombe sur le texte brut).

---

## 2026-12-02 - v0.13.3 : la pluie suit l'orientation du bâtiment

- Retour avec capture : un toit montre des traînées de gauche à droite, même en Monde.
  Explication donnée : le « bas » n'est jamais cassé par une rotation autour de Y ; ce sont les
  étirements X (axe du monde) qui changent de sens d'un bâtiment tourné à l'autre. Autre piste non
  confirmée : flaques sur les toits (seuil sol permissif) -> demandé de vérifier l'aperçu Flaques.
- Décision (« go ») : mode Objet = P - ancre, tourné par l'orientation de l'asset autour de Y.
- Testé : check.py (pur + scène simulée). PAS testé dans Maya (🧪).
- En attente : quel aperçu montre les traînées du toit (Flaques ? Coulures ? texture ?).

## 2026-12-02 - v0.13.2 : repère Objet à l'échelle du monde

- Demande : en mode Objet, scaler l'objet doit se comporter comme en Monde ; garder l'effet (un
  motif par objet) ; la pluie toujours de haut en bas.
- Décision : Objet = P monde - ancre de l'asset (bas-centre de sa boîte), ancre en user data par
  shape. Donne : motif propre à chaque objet, échelle et sens du monde. Contrepartie : l'ancre est
  calculée par l'outil, il faut recalculer après un déplacement (automatique à chaque action).
- Triplanaires (textures) laissés en monde : aiTriplanar n'a pas d'entrée de position.
- Testé : check.py (pur + scène simulée). PAS testé dans Maya : entrée `P` de aiNoise, rendu (🧪).

## 2026-12-02 - v0.13.1 : fatal error en ajoutant un calque texture

- Retour : fatal error en ajoutant des calques texture. Diagnostic d'abord, sans toucher au code
  (demande de Jérémie), puis « go corrige ça ».
- Cause : un ajout changeait la « structure » -> reconstruction complète : tous les noeuds des
  calques supprimés et recréés sous les mêmes noms (nommage par index L00_, L01_...) pendant
  l'IPR. En plus, `_set` réécrivait les chemins de texture à chaque réglage.
- Décision : identité stable par calque (uid dans le JSON), mise à jour incrémentale, noms jamais
  réutilisés, `_set` qui n'écrit que si ça change. Pas de pause automatique de l'IPR (commande
  MtoA non vérifiée) : à ajouter si un crash persiste en retirant un calque.
- Testé : scène simulée (check.py) ; le même scénario sur le code 0.13.0 : 5 noeuds supprimés et
  recréés sous le même nom. PAS testé dans Maya (🧪).

## 2026-12-02 - v0.13.0 : repère de la pluie, calque AO

- Demande : mixer avec l'AO et régler ses paramètres ; choisir le repère monde / objet, car la pluie
  part « de gauche à droite et de haut en bas ».
- Cause trouvée : depuis la v0.3, fondu des coulures en espace OBJET (Po + sommets en objet) mais
  bruits des stries / taches en MONDE. Sur un objet tourné, les deux directions se croisent.
- Décision : un seul repère pour tout, au choix ; défaut Monde (le cas du set dress, et le cas
  d'un asset Z-up). Stocké sur JTB_Wet_amount (jtbSpace), dans les presets.
- AO : un type de calque (pas un réglage de base) pour rester léger ; deux entrées prêtes
  (creux mouillés / abri au sec) au lieu de faire régler mode + inversion.
- Testé : check.py (tests purs), capture Qt (docs/img/wetness_ao_space.png). PAS testé dans Maya :
  noms d'attributs aiAmbientOcclusion (farClip, spread, samples) et unités de farClip (🧪).

## 2026-12-02 - v0.12.3 : masque terne

- Retour : « je voyais en 0.11.1, pourquoi je vois plus bien… c'est la preview mask le problème ».
- Comparaison ligne à ligne de `preview_mask` entre 0.11.1 et 0.12.1 : identique (seul ajout :
  `keep_selection`). Ce qui avait changé : les défauts des calques (opacité 0.6, bruit 0.35-0.65,
  hauteur 10-50 inversée), donc un masque final plus faible. Décision : retour aux défauts 0.11.1.
- Leçon : un « conseil » ne doit pas modifier silencieusement un défaut existant.
- Testé : check.py. PAS testé dans Maya (🧪).

## 2026-12-02 - v0.12.2 : aperçu du masque

- Retour : « j'arrive plus à voir le masque au rendu, tu as fait quoi dessus ? ».
- Constat : en 0.12.1, `preview_mask` n'avait changé que par `keep_selection()` ; la recherche des SG
  (`listConnections(shader.outColor, type=shadingEngine)`) ne voyait ni les SG branchés via un mix
  ni `aiSurfaceShader` (qu'Arnold lit avant surfaceShader). Cause exacte non reproduite hors Maya.
- Décision : aperçu robuste (SG via listHistory aval + sélection, aiSurfaceShader aussi), message
  clair s'il n'y a rien, détail dans le Script Editor.
- Testé : graphe simulé dans check.py. PAS testé dans Maya (🧪).

## 2026-12-02 - v0.12.1 : pluie stable et allégée

- Demande : fatal errors avec la pluie, désélection quand on change l'échelle d'une texture, trop
  de paramètres (« 2-3 avec des recommandations »).
- Cause probable des fatal errors : `set_layers` supprimait et recréait TOUS les noeuds des calques
  à chaque mouvement de slider, pendant que l'IPR Arnold les lisait. Décision : mise à jour sur place
  quand la structure (type, mode, actif, projection, canal) ne change pas ; sinon débrancher le
  masque avant de supprimer. Désélection : createNode sélectionne le noeud -> `keep_selection()`.
- UI : SECTIONS en 7-uplets (… conseillé, avancé) ; case « Réglages avancés » ; calque : « Avancé ».
- Testé : check.py (tests purs de `structure()`), captures Qt hors Maya (docs/img/wetness_light.png).
  PAS testé dans Maya : stabilité IPR réelle (🧪).

## 2026-12-02 - v0.12.0 : Quick Sets

- Demande : des selection sets « rapides à sélectionner et à créer, interface ultra rapide et neat,
  facile d'accès », et « montre-moi un visuel quand c'est fait ».
- Décision : une BARRE « SETS » dans la toolbox (comme MAYA / VUE) plutôt qu'une fenêtre de plus :
  zéro clic pour y accéder. Vrais objectSets Maya marqués jtbQuickSet (+ Quick Select Sets de Maya).
- Visuel : capture avec des sets d'exemple (`JTB_DEMO_SETS=1 python dev/ui_preview.py`), relue et
  corrigée (fond clair, couleurs criardes, débordement -> FlowLayout) ; `docs/img/quick_sets.png`.
- Testé hors Maya : nom deviné, couleurs, libellés ; construction des fenêtres. Dans Maya : TESTS § 15.

---

## 2026-12-02 - v0.11.1 : contour (falloff) du blanc

- Demande : « ce qui gère le contour de ce qui est blanc pour avoir le falloff ». Existait mais caché
  (une « Douceur » partagée ; seuils bas / haut dans les calques). Rendu explicite : flaques avec
  couverture + bord propres ; calques : seuil + falloff + forme (bias de l'aiRange). Conversion
  seuil / falloff <-> bas / haut testée.

---

## 2026-12-02 - v0.11.0 : calques de pluie, ORM, Origine, respirer

### Demandes
- « Origine » dans la barre du haut (pivot en bas + centre du monde) ; pluie : calques custom
  (textures), add / subtract / multiply, illimités (« je ne peux pas en avoir plus de 3 ») ;
  étirement X / Y surtout des flaques ; maps _ORM / _ARM / _AORM (R = AO, V = rough, B = metal) ;
  « respirer » ; barre de recherche ; titre de fenêtre bloqué sur 0.4.0 alors que l'UI dit 0.10.1.

### Décisions
- Calques PAR-DESSUS la base existante, reconstruits à chaque modification depuis un JSON stocké sur
  `JTB_Wet_mask` (sortie stable : les shaders ne sont jamais rebranchés). Mélanges en noeuds Maya
  traduits par Arnold (plusMinusAverage, multiplyDivide, blendColors, clamp). `combine()` = le même
  calcul en Python, testé.
- Flaques : leur propre bruit, pour les étirer sans déformer les taches des murs.
- ORM : `core/texmaps.py` partagé ; l'occlusion est ignorée (pas d'entrée AO dans aiStandardSurface).
- Titre 0.4.0 : l'état du workspaceControl mémorisé par Maya ; on le supprime et on force le label.
- La barre de recherche existait (en-tête) : rendue plus visible (Ctrl+F, Entrée ouvre).

### Testé (hors Maya)
- check.py OK : calques (normalisation, 4 modes, bornes, 12 calques, désactivé, presets), maps
  packées (9 noms, 4 outils), captures de la fenêtre principale et de la pluie. Dans Maya : TESTS § 14.

---

## 2026-11-30 (suite 15) - v0.10.1 : Assign+ avait échoué en vrai

- Retour de Jérémie (premier test réel d'Assign+) : 3 meshes -> HDRI2_SG, « cannot make assignment
  to 'HDRI2_SG' shader », 0 assigné. « Je t'ai dit que ça devait marcher coûte que coûte. »
- Mes erreurs : j'ai supposé la cause côté MESH (instObjGroups) ; le message sur 3 meshes différents
  désignait le SG (renderPartition perdu). Et je me fiais à l'absence d'exception alors que Maya ne
  fait qu'un warning.
- Correctif : escalade vérifiée (isMember) mesh -> SG -> nouveau SG -> reconstruction du mesh.
  Simulation de Maya ajoutée à check.py ; l'ancien moteur échoue ces tests, le nouveau passe.
- Testé : simulation hors Maya uniquement. À reconfirmer sur ses meshes (TESTS § 13.2b).

---

## 2026-11-30 (suite 14) - v0.10.0 : Assign+

### Demande
- « Connection not made » (HDRI2_SG -> ...mesh2Shape) de temps en temps, « ça me rend fou » :
  forcer l'assignation quoi qu'il arrive, et une interface d'assignation meilleure que
  l'Hypershade (textures sélectionnées dans l'Hypershade + mesh dans le viewport).

### Décisions
- Moteur unique `core/shading.force_assign` : essayer ; si refus, réparer la SHAPE (déverrouiller,
  couper ses connexions instObjGroups / compInstObjGroups vers des SG, lambert1) puis réessayer.
  Les causes qu'on ne peut pas forcer sont DITES : objet référencé, SG de dôme / light.
- Textures seules -> aiStandardSurface (nomenclature) ; shader + textures -> branchées dessus :
  c'est la greffe « Brancher la sélection » de l'entonnoir, faite au bon endroit.
- Prévention : contrôle Scene Doctor « Assignations emmêlées » + mesh de test dans le Crash Test.

### Testé
- Hors Maya : logique pure (classification surface / light, composants, nom deviné, type de map),
  construction de la fenêtre + capture. Dans Maya : TESTS § 13 (🧪), à commencer par Tangled_Box.

---

## 2026-11-30 (suite 13) - v0.9.0 : zone Labo

- Jérémie : « j'ai pas de zone lab dans la toolbox ? ». Proposée pendant l'entonnoir, jamais
  faite (en attente de validation). Faite maintenant, en GÉNÉRIQUE : une catégorie qui liste les
  scripts de SON dossier Labo plutôt qu'un dossier `labo/` du dépôt avec des scripts de prod
  (dépôt public : scripts de collègues sans licence interdits). Le dépôt ne livre qu'un exemple.
- Lancer = bloc d'undo + exceptions attrapées. Description lue dans la docstring ou les
  commentaires de tête (« Titre - ce que ça fait »), lignes recollées pour la lecture.
- Testé hors Maya : description (Python / MEL / sans), nom de fichier, recollage, seul l'exemple
  versionné, construction de la fenêtre + captures. Dans Maya : TESTS § 12 (🧪).

---

## 2026-11-30 (suite 12) - v0.8.3 : copie par-dessus, même dossier

- Jérémie installe en copiant le contenu du zip DANS son dossier existant (lecteur réseau), puis
  en glissant l'installeur. Reproduit hors Maya : la 0.8.2 gardait la 0.4 (même dossier = pas de
  purge ; ancien `INSTALL_DRAG_DROP.py` laissé par la copie).
- Corrigé : purge systématique à l'installation ; étagère qui compare la VERSION disque / mémoire ;
  suppression des anciens installeurs du dossier. Rejoué : 0.4 en mémoire -> copie 0.8.3
  par-dessus -> installeur et étagère donnent 0.8.3. Test ajouté. Dans Maya : à confirmer.

---

## 2026-11-30 (suite 11) - v0.8.2 : la 0.8.1 n'avait pas corrigé le vrai problème

### Ce qui s'est passé
- Jérémie : « j'ai toujours v0.4 ». Mon correctif 0.8.1 visait le module de la TOOLBOX resté en
  mémoire ; or c'est l'INSTALLEUR lui-même qui l'était. Maya importe le fichier glissé par son
  nom de module : `INSTALL_DRAG_DROP` (0.4) était déjà importé, et l'installeur 0.4 avait mis
  son dossier en tête du sys.path. Glisser le fichier 0.8.1 exécutait donc le code 0.4 : mon
  nouveau code ne tournait jamais. Mon test simulait le mauvais scénario.

### Décisions
- Nom d'installeur UNIQUE par version (`INSTALL_JeremToolbox_<version>.py`) : seule correction
  qui marche même si une ancienne version a été installée dans la même session.
- `check.py` : simulation du mécanisme réel (ancien installeur importé, nouveau déposé) +
  nom = VERSION ; règle écrite dans CLAUDE.md. Démontré : même nom -> « old » s'exécute.
- Procédure de secours dans INSTALL.md pour débloquer sans relancer Maya.

### Testé
- Hors Maya : simulation du glisser-déposer (ancien installeur en mémoire) -> le nouveau
  s'exécute ; toolbox 0.4 en mémoire -> 0.8.2 chargée. Dans Maya : à confirmer par Jérémie.

---

## 2026-11-30 (suite 10) - v0.8.1 : réinstaller montrait la 0.4

### Problème (remonté par Jérémie au premier test)
- Glisser l'installeur de la 0.8 dans un Maya qui avait déjà chargé la 0.4 affichait la 0.4.
  Cause : `import jerem_toolbox` renvoie le module DÉJÀ en mémoire (Python ne relit pas le
  dossier) ; les boutons d'étagère n'ajoutaient leur dossier au `sys.path` que s'il n'y était
  pas, donc pouvaient rester derrière l'ancien. Erreur de conception de mon installeur.
- Consigne : « fais attention à ça, ça ne doit pas se refaire ».

### Décisions
- Un seul bloc de démarrage (`BOOTSTRAP`) partagé par l'installeur et TOUS les boutons
  d'étagère : dossier en tête du `sys.path`, modules d'un autre dossier oubliés.
- **Test de non-régression bloquant** dans `check.py`, et preuve qu'il attrape le bug : en
  remettant l'ancien code, `check.py` échoue (« REINSTALL (carte) garde l'ancienne version »).
- Visibilité : version + dossier au survol, dans le Script Editor, et alerte si plusieurs
  dossiers de toolbox coexistent.

### Testé
- Simulation hors Maya (deux dossiers 0.4 / 0.8, l'ancien chargé en premier) : installeur,
  étagère, carte -> 0.8. Pas encore dans Maya (🧪) : Jérémie re-glisse l'installeur.

---

## 2026-11-30 (suite 9) - v0.8.0 : Paramètres, nomenclature, passes de nettoyage

### Demandes
- « Les outils de rename et de checking de hiérarchie doivent couvrir tous les cas de mes
  nomenclatures. Y a-t-il des règles minimales ? Shaders _SH et _SG, groupes _grp, mesh _mesh... »
- « Refais des passes de sanitize, genre _MAT et _SH : je dois pouvoir choisir dans une section
  paramètres. » « Une section paramètres qui permet d'adapter certains trucs génériques, pense-la
  bien, c'est important. »

### Constat (honnête)
- Non, tout n'était pas couvert, et c'était incohérent : la toolbox créait des shaders en `_MAT`
  alors que Jérémie utilise `_SH` ; le SG était `_SG` ou `SG` collé selon l'outil ; rien ne
  CONTRÔLAIT la nomenclature ni la hiérarchie (Scene Setup créait, ne vérifiait pas).

### Décisions
- **Une seule source de vérité** pour les noms (`core/nomenclature.py`) et pour les réglages
  génériques (`core/settings.py`, registre déclaratif d'où la page est construite). Chaque
  réglage déclare les outils qui l'utilisent : la page le dit, `check.py` vérifie qu'ils existent.
- **Choisir un suffixe ne perd rien** : l'ancien passe en variante reconnue ; la passe de
  nettoyage renomme l'existant. Défauts = habitudes de Jérémie (`_SH`, `_SG`).
- **Règles minimales** retenues (9), toutes désactivables ; « lettre de variante + numéro »
  (`Barrel_B02`) accepté pour ne pas casser une convention courante.
- **Passe de nettoyage = toujours une liste avant d'agir** (cochable, corrigeable à la main) ;
  confirmation si toute la scène ; un Ctrl+Z ; jamais de noeud référencé ni de noeud par défaut.
- Clés de préférences existantes réutilisées : aucun réglage perdu en mettant à jour.

### Testé (hors Maya)
- `dev/check.py` OK : 12 cas de nomenclature, noms conformes non signalés, nom par défaut, SG =
  shader, choix `_MAT` -> `_SH` en variante, bornes, registre de réglages, hiérarchie attendue /
  comparaison ; construction de toutes les fenêtres ; captures de la page Paramètres relues
  (un défaut de fond corrigé).

### Pas testé (🧪 : docs/TESTS.md § 11)
- Passe de nettoyage sur une vraie scène, outils créateurs avec `_SH`, contrôle Hiérarchie, ACEScg.

---

## 2026-11-30 (suite 8) - v0.7.0 : Path Mapper, StandIn Tools, micro-gains, cohérence design

### Demandes
- « Ok, valide l'entonnoir, attaque Path Mapper puis StandIn Tools. »
- « Et les idées de micro-gains également. »
- « Recheck l'UI/UX ; j'ai besoin d'une cohérence design approfondie. » (Jérémie réinstalle ensuite.)

### Décisions
- **Path Mapper devient un outil** (et non une greffe du Texture Manager) : il couvre 8 familles
  de chemins + les références. Le Texture Manager et le Scene Doctor y renvoient. Aucun chemin
  écrit dans l'outil (dépôt public) : tout est dans la table de l'artiste, en JSON.
- **« Deviner »** : un fichier introuvable + l'endroit où il est vraiment = la règle (dossiers
  communs en fin de chemin). On vote sur tous les introuvables, la règle la plus utile d'abord.
- **StandIn Tools** : masque d'export « asset » par défaut (géométrie + shaders + overrides +
  color manager + operators), « tout exporter » en option (comportement de nb_assExporter).
  Recentrage à l'origine pendant l'export, le StandIn reprend la matrice de l'objet.
- **Cohérence design** : charte écrite (`docs/DESIGN.md`) et vérifiée par `check.py` pour ne
  pas régresser. Les 13 outils encore en fenêtres cmds sont **habillés** à l'ouverture (même
  en-tête, mêmes couleurs) plutôt que réécrits : réécrire ~13 000 lignes d'interface sans
  pouvoir les tester dans Maya aurait été plus risqué que bénéfique. Leur passage en Qt est au
  backlog, les petits d'abord.
- L'en-tête des fenêtres cmds passe par `setMenuWidget` : l'arbre des contrôles Maya n'est pas
  touché, donc les noms de contrôles que ces outils utilisent restent valides.

### Testé (hors Maya)
- `dev/check.py` OK : Path Mapper (règles, casse, UNC, séparateurs, devinette, jetons), StandIn
  (versions sur un vrai dossier, nom, boucle), même taille, région de rendu, liens Scene Doctor /
  cartes -> étapes, **lint de charte** sur toutes les fenêtres ; construction de toutes les fenêtres.
- Audit visuel des 19 fenêtres Qt + en-tête cmds, corrections relues en captures.

### Pas testé (🧪 : Maya 2022, docs/TESTS.md § 10)
- Export .ass réel, remplacement par StandIns, boucles ; remap réel (dont références) ;
  orientation de la région du Render View ; habillage des fenêtres cmds (rien de coupé ?).

---

## 2026-11-30 (suite 7) - v0.6.0 : Model Check, Enchaînements, backlog

### Demandes
- « Je voulais un quality check de modélisation » (zip de modelChecker joint).
- « Une page d'enchaînements, type recette, où je peux enchaîner plusieurs scripts. »
- Backlog : remplacer le shader de la sélection, damier auto, UDIM glisser-déposer, empreinte
  d'instance avec hash des UV, Ingest choix du modèle + par lot, liste finale de l'entonnoir.
- « Fais tout ce qu'il faut dans Maya UI/UX, garde les GIF illustratifs. »

### Décisions
- **modelChecker est sous licence MIT** : on peut reprendre en citant. On reprend la LISTE de
  contrôles et leurs critères ; le moteur est réécrit en une passe par mesh (l'original refait
  un itérateur par contrôle). Licence recopiée dans `docs/THIRD_PARTY.md`.
- **Pas de doublon avec Scene Doctor** : doublons, shapes, historique, groupes vides appellent
  les fonctions du Scene Doctor, filtrées sur l'asset. Sémantique inversée gérée : modelChecker
  signale un shader assigné (livraison modeling = lambert1) ; on propose les deux contrôles
  « Sans shader » (set dress) et « Shader assigné » (livraison modeling), selon le profil.
- **Enchaînements sans code libre** : un catalogue fermé d'étapes. Un JSON partagé ne peut rien
  exécuter d'autre ; c'est le garde-fou principal d'un fichier qui circule.
- **Un enchaînement = un bloc d'undo**, sélection de départ remise avant chaque étape, sauf
  les étapes « Sélection » qui la changent pour la suite. Snapshot automatique si une étape
  rouge est présente. Messages viewport coupés (`quiet()`), le journal de la fenêtre les remplace.
- **Remplacer le shader** : brancher le nouveau shader sur les shading groups existants plutôt
  que réassigner les objets. Les assignations par face et les autres objets qui partagent le
  shader suivent, sans rien recalculer.
- **Hash des UV** : md5 des UV arrondies à 1e-4, dans l'ordre des indices (deux vraies copies
  ont le même ordre). La règle « nombre de sommets / faces » reste en bouton « UV libres ».
- **Ingest par lot** : chaque zip, modèle ou sous-dossier = un asset ; le dossier extrait d'un
  zip et les dossiers `.fbm` ne comptent pas en double. Rangement côte à côte sur X.
- **Entonnoir** : liste finale écrite (INVENTAIRE.md § 4), rien codé avant validation.
- **GIF** : on garde le style illustratif (demande explicite).

### Testé (hors Maya)
- `dev/check.py` OK : tests purs Model Check, Enchaînements (validation, catalogue, 6 fournis
  valides), Ingest par lot et choix du modèle sur un vrai dossier temporaire, hash UV ;
  construction de toutes les fenêtres (PySide6 offscreen) ; captures UI relues et corrigées.

### Pas testé (🧪 : Maya 2022 avec docs/TESTS.md, sections 5b et 9)
- Model Check sur de vrais meshes (itérateurs OpenMaya, `polyUVOverlap`, passage en mode
  composant) ; Enchaînements de bout en bout (undo global, pause, étagère) ; remplacement de
  shader ; Ingest par lot ; glisser-déposer dans Smart Assign.

---

## 2026-11-30 (suite 6) - v0.5.0 : Modeling & UV, UDIM, réglages JSON, tests

### Demandes
- Scénarios de test rapides pour éprouver la toolbox.
- Les P2 : suffixes éditables, vignette Arnold sphère, revue et export dans Ingest,
  « envoyer à la scène voisine », mode présentation.
- Une interface UV inspirée de « Straight UVs Maya » (fonctions seulement, code original).
- NGon Fixer, UDIM Texture Assigner, Grid Fill : « tout doit être corrélé, questionne si
  c'est une upgrade ; si oui on ajoute sans détruire ».
- JSON partout où c'est utile ; plusieurs icônes ; un 2e bouton d'étagère si ça allège.

### Décisions
- **Corrélation** (détail dans `docs/AMELIORATIONS.md`) : UDIM Texture Assigner = upgrade
  d'Assign by Mesh Name -> **Smart Assign** avec 2 onglets, l'onglet d'origine est intact.
  NGon Fixer = nouvel outil, mais Scene Doctor gagne le contrôle « N-gons » qui y renvoie.
  Grid Fill = nouvel outil ; NGon Fixer et Grid Fill partagent `tools/modeling/topo.py`.
- **Nouvelle catégorie Modeling & UV** plutôt que de charger Shading : UV Straighten y migre.
  Le 2e bouton d'étagère ouvre la toolbox directement dessus (`show(category="modeling")`).
- **Grid Fill, aperçu en direct** : chaque réglage annule puis refait le remplissage. Garde-fou :
  on n'annule que si la dernière entrée d'undo est notre bloc nommé `jtbGridFill`. Sinon,
  l'aperçu s'arrête et le dit, plutôt que d'annuler un geste de l'artiste.
- **NGon Fixer** : un n-gon convexe reçoit un sommet central posé sur la courbure (formule de
  la flèche d'une calotte, d'après les normales du bord), puis un rayon sur deux est supprimé
  (jamais deux voisins : n impair = un triangle). Un n-gon concave est triangulé puis
  regroupé (Quadrangulate de Maya).
- **UDIM** : la tuile d'une face = la tuile du centre de ses UV. Chaque tuile est lue telle
  quelle (wrap actif), sans place2d décalé.
- **JSON** : un seul format signé (`jerem_toolbox_settings`) pour tous les réglages ; les
  presets d'outil vivent dans `Documents/maya/jerem_toolbox/presets/<outil>.json`.
- **Sauvegarde en cours d'itération** : à la question « tu fais des backups du journal ? »,
  la réponse honnête était « pas assez » (rien n'était poussé depuis la 0.4). Désormais :
  note de reprise en haut de ce journal + commit intermédiaire poussé dès que `check.py` est vert.

### Testé (hors Maya)
- `dev/check.py` OK : imports, registre, tests purs (topologie : convexité, rayons à supprimer
  pour n = 5 à 16, centre plat / bombé ; segments auto ; tuiles UDIM ; types de maps ; scan
  UDIM qui préfère la source au .tx ; réglages JSON pack / unpack / refus d'un JSON étranger),
  scan des chemins studio, construction de toutes les fenêtres Qt (PySide6 offscreen).
- Captures `dev/ui_preview.py` : fenêtre principale sur Modeling, NGon Fixer, Grid Fill, Smart
  Assign (2 onglets), UV Straighten, Wetness. Critique et corrections dans AMÉLIORATIONS.

### Pas testé (🧪 : à faire dans Maya 2022 avec docs/TESTS.md)
- Tout ce qui touche la géométrie et Arnold : UV Straighten, NGon Fixer, Grid Fill, Smart Assign
  UDIM, Crash Test, vignette Arnold (kick), export d'Ingest, bouton d'étagère Modeling.
- Points précis à surveiller : flags de `polyCloseBorder` / `polyExtrudeFacet` selon la version,
  sens de rotation de `polyEditUV` (vérifié par le code, à confirmer), indices des faces de la
  sphère trouée du Crash Test.

---

## 2026-11-30 (suite 5) - v0.4.0 : bibliothèque de shaders

### Demande
- « J'ai ces shaders qui sont cool, place-les dans un dossier pour que je puisse save et
  import mes shaders. Les scripts d'import et d'export doivent pointer vers ce dossier. »

### Ce que l'analyse des 5 .ma a montré (et décidé)
- Exportés depuis la prod, ils contenaient : environ 130 `requires` vers des plugins d'autres
  studios, plus de 100 `dataStructure`, et surtout des blocs `select -ne :defaultColorMgtGlobals`
  / `:defaultResolution` / `:defaultRenderGlobals` / AOV de `initialShadingGroup`.
  **Importer un tel fichier peut changer l'OCIO, la résolution et les AOV de la scène
  courante.** D'où le nettoyeur `core/ma_sanitize.py`, appliqué à l'enregistrement ET à
  l'import, et aussi aux .ma passés par Ingest.
- Dépôt public : chemins `/s/prods/...` et namespaces de prod retirés. Les noms de fichiers
  et de productions sont neutralisés (`GlassShader_Jerem_fant` -> `Glass_FacadeJitter`...).
  Les textures (souvent tierces : Textures.com, Megascans) ne sont pas versionnées.
- Les colorspaces des fichiers sont ceux de l'OCIO studio (`srgb_texture`, `raw`,
  `rec709_gamma22`). À l'import, ils sont adaptés à la config de la scène, s'ils n'y existent pas.
- Import dans un namespace temporaire, nœuds suivis par UUID (les renommages de Maya en
  cas de conflit de noms ne perdent plus de nœud).

### Testé
- Hors Maya : le nettoyeur sur les 5 fichiers (574 -> 236 lignes pour le plus gros, plus
  aucun chemin studio), le test dédié dans `dev/check.py`, et la fenêtre construite et capturée.
- **À tester dans Maya** : import, assignation, vignette par playblast, relink des textures.

---

## 2026-11-30 (suite 4) - v0.3.0 : gagner du temps partout, Ingest, garde-fous

### Demandes de Jérémie
- « Raccourcis vers Render Settings, render layers, Hypershade, Reference Editor, UV Editor. »
- « Le but est de me faire gagner du temps : pense à plein de petites choses de ce style. »
  -> devient une **règle du projet** (CLAUDE.md) : chaque itération apporte des micro-gains.
- « Pouvoir ingérer n'importe quoi (Sketchfab, Blender, n'importe quel site ou DCC) et
  avoir textures et géo clean à chaque fois. »
- Backlog : page Recettes, Scene Doctor (UV sets vides, .tx, aperçu des doublons), OSL /
  anti-tiling, Wetness (sommets auto, flaques plates). « Mets des garde-fous. »

### Décisions
- **Anti-tiling en natif** (aiUvTransform + aiUserDataFloat) plutôt qu'avec l'OSL
  randomUVW : même résultat, sans installation sur la ferme, compatible GPU. L'OSL reste
  disponible dans un onglet « Bibliothèque ».
- **Ingest** : import dans un namespace temporaire pour ne toucher QUE les nouveaux noeuds.
  Échelle auto = heuristique simple et visible (moins de 5 unités depuis un FBX / OBJ / USD /
  ABC -> x100), affichée dans le rapport, forçable dans la fenêtre.
- Correspondance textures <-> matériaux : tokens (BaseColor, T_Rock_D, metallicRoughness,
  ORM...), clé normalisée, puis exact > approché > rien. Le rapport dit « exact » ou
  « approché », pour que l'artiste sache où regarder.
- **Wetness** : sommets des coulures en espace objet (Po) : plus besoin de recalculer
  quand on déplace. Recalcul automatique à chaque Mouiller et à chaque aperçu, pour migrer
  les réseaux v0.2.

### Trouvé grâce aux garde-fous
- Le nouveau test UI de `dev/check.py` a trouvé une incompatibilité **PySide6** (Maya 2025)
  dans la fenêtre principale, corrigée.
- Relecture de pyflakes sur les outils intégrés : bug d'origine de Thumb Cam corrigé.
  Restent des imports inutiles inoffensifs dans les scripts d'origine (non touchés exprès).

### Testé
- Hors Maya : `dev/check.py` OK (26 outils, 11 actions, 8 bascules de vue, toutes les
  fenêtres Qt construites, détection des maps d'Ingest, zip piégé refusé).
- **Toujours rien dans un vrai Maya** : c'est le prochain jalon (Jérémie teste cette version).

---

## 2026-11-30 (suite 3) - v0.2.0 : risques prioritaires, P1, aperçus animés

### Fait
- Les 3 risques prioritaires du journal d'améliorations sont corrigés :
  1. Scene Doctor : purge des shaders inutilisés limitée à leur réseau **exclusif**
     (`exclusive_network`). Un noeud partagé, référencé, système ou verrouillé n'est jamais
     supprimé.
  2. Copies -> instances : « empreinte » de chaque objet (topologie de chaque mesh,
     shading groups y compris par face, nombre de sous-objets). Une copie différente est
     ignorée et la raison est écrite dans le Script Editor.
  3. Wetness : échelle de la scène (cm / m / dm / mm) appliquée à toutes les fréquences de
     bruit. Les sommets des coulures sont convertis en cm (unité interne Maya, celle
     qu'exporte MtoA) depuis l'unité de travail.
- P1 « mode un mesh = un jeu de textures » : fait en **outil séparé** (Assign by Mesh Name)
  plutôt qu'en modifiant les 2 000 lignes de l'Arnold Texture Builder. C'est moins
  risqué, ça marche avec n'importe quel builder, et ça montre un aperçu avant d'assigner.
- Demande de Jérémie : « un preview de ce que font les outils, un GIF ». Aperçus animés
  intégrés (aide + panneau du bas), 7 GIF générés, captures perso prioritaires.
- Ajouts : section Récents, Recharger ferme les fenêtres d'outils.

### À vérifier dans Maya
- Hypothèse : Arnold voit les positions en cm (unité interne). Si les coulures partent
  d'une mauvaise hauteur dans une scène dont l'unité de travail n'est pas le cm, le noter.
- Purge exclusive : vérifier sur une scène réelle que rien d'utile n'est supprimé (Ctrl+Z possible).
- QMovie (GIF) dans le Qt de Maya 2022 : plugin d'image GIF présent en standard, à confirmer.

---

## 2026-11-30 (suite 2) - v0.1.0 : journal d'améliorations

### Fait
- Demande de Jérémie : « tenir un journal d'améliorations à chaque itération pour prévenir
  les problèmes, séparé en UI/UX, tools, scripts ». Création de `docs/AMELIORATIONS.md`,
  avec 5 domaines (UI, Outils, Code, Installation, Doc), un niveau de risque par problème,
  la prévention associée et un backlog priorisé.
- `CLAUDE.md` : la mise à jour de ce journal devient une règle du dépôt, à chaque itération.
- La relecture a fait ressortir des risques. 4 ont été corrigés tout de suite (recherche
  sans accents, regex du Renamer, rayons du « poser sur la surface », chemin de
  l'installeur). Les autres sont notés avec leur parade dans AMELIORATIONS.md.
- `dev/check.py` protège maintenant le dépôt public (chemins studio) et la doc (à jour).

### Décidé
- Installation : le dossier peut être posé n'importe où, puis glisser-déposer. Le bouton
  retient l'emplacement : si le dossier est déplacé, il faut refaire le glisser-déposer.

---

## 2026-11-30 (suite) - v0.1.0 : coulures et numérotation

### Fait
- Version renumérotée **0.1.0** (rien n'a encore tourné en production). Le tag local
  v1.0.0 a été supprimé. Le tag `v0.1.0` est à créer depuis GitHub (Releases), car la
  session Claude ne peut pas pousser de tags.
- **Wetness** refait pour coller aux références de Jérémie (taches façon marbre,
  coulures verticales en V depuis le haut) :
  - taches : aiNoise monde, 6 octaves + distorsion -> aiRange ;
  - coulures : distance au sommet de l'objet (aiStateVector P, aiUserDataFloat sur
    `mtoa_constant_jtbTop` / `jtbHeight`), longueur variable par colonne (aiNoise sans
    variation verticale -> pointes en V), stries en aiNoise étiré, OU sa propre texture
    de coulures en aiTriplanar, bande saturée sous l'arête, grain ;
  - aperçu de chaque étape du masque au rendu (aiFlat temporaire, restauration exacte).
- La recette a d'abord été mise au point hors Maya (`dev/preview_wetness.py`), pour régler
  les valeurs par défaut sur une image avant de les traduire en noeuds.

### À vérifier dans Maya
- Noms des sorties : `aiStateVector.outValueY`, `aiUserDataFloat.outValue`. L'outil essaie
  plusieurs noms et prévient s'il ne trouve pas.
- Orientation de la texture de coulures en aiTriplanar sur les faces X / Z (elle doit
  « tomber » vers le bas). Sinon, il faudra exposer `rotate`.
- Échelles par défaut pensées pour une scène en centimètres (taches d'environ 1 m).

---

## 2026-11-30 - v0.1.0 (premier commit, alors numéroté 1.0.0) : la grande refonte

### Point de départ
- Ancienne toolbox `MyToolbox` v0.8.5 : 78 boutons dans 13 onglets, plus des dossiers
  Blender / Houdini / Substance.
- Trois fichiers `hello*.txt` (environ 21 000 lignes) : les scripts récents, collés à la
  suite. Découpés automatiquement puis à la main en **26 scripts**. Certains blocs en
  contenaient plusieurs (ex : Thumb Cam + Auto Arnold Shaders).
- Demande : *« la ultimate toolbox, que l'essentiel, générique, focus Maya, set dress,
  ranger / clean les scènes, reconstruire les shaders avec contrôle des colorspaces,
  documenté, versionnable, UI/UX nickel, artist oriented »*, plus un outil de checklists
  et un outil de pluie / wetness.

### Décisions
1. **Un registre unique** (`jerem_toolbox/registry.py`) décrit chaque outil : nom, quand,
   comment, risque, icône, module. L'UI, la doc GitHub et la doc HTML en sont générées,
   donc elles ne peuvent pas diverger.
2. **Garder la logique des scripts récents qui marchent** (Texture Builder, Material
   Unifier, SetDress Organizer, TX Converter...). Ils sont intégrés presque tels quels :
   auto-lancement retiré, chemins studio neutralisés, en-tête de traçabilité ajouté.
   Les réécrire aurait fait perdre des mois de cas particuliers réglés en production.
3. **Réécrire les petits scripts** (pivots, lock, random, renommage, colorspace...) en
   quelques outils cohérents : Transform Tools, Renamer, Texture Manager, Scene Doctor.
   Avant, une même action existait en 2 ou 3 variantes.
4. **9 versions de builder de shaders, 2 outils gardés** :
   - *Arnold Texture Builder* (ex KB3D 1.4) : dossier de textures -> shaders, matériaux
     FBX remplacés par correspondance de nom. C'est le plus complet (verre, émissif,
     coulures, .tx, colorspaces de la config OCIO).
   - *Material Unifier* (ex BMS 1.4) : **nettoyage et fusion** des matériaux dupliqués à
     l'import FBX. Cette fonction n'existait nulle part ailleurs.
5. **Artist oriented** : chaque fenêtre affiche « Quand : ... » en tête, une pastille de
   risque (SÛR / MODIFIE / SAUVEGARDE AVANT), un bouton **?** avec la fiche complète,
   des messages en français, et un seul Ctrl+Z par clic.
6. **Dépôt public**, donc on n'y met **pas** :
   - les originaux bruts (chemins `/s/prods/...`, code venu du studio) ;
   - le Material Manager (outil tiers) ;
   - les shaders OSL reçus (pas de licence).
   Ils restent dans l'archive locale. Si le dépôt passe en privé, on pourra ajouter un
   dossier `_archive/`.
7. **Nommage** : le package reste `jerem_toolbox`, pour la continuité avec les boutons
   de shelf existants. Version 0.1.0, à la demande de Jérémie : c'est la première itération.

### Ce qui a été vérifié (et comment)
- `python dev/check.py` : les 29 entrées du registre pointent vers un module et une
  fonction qui existent, ont une icône et une doc. Tous les modules s'importent. Les
  fonctions pures sont testées : noms FBXASC, `pasted__`, numérotation, rôle couleur /
  donnée d'après le nom de fichier, colorspaces Maya et ACES, Save +1 sans écrasement.
- `vermin -t=3.7-` : tout le code est compatible **Python 3.7 (Maya 2022)**.
- `dev/ui_preview.py` : toutes les fenêtres ont été affichées hors Maya (PySide6 + faux
  module maya), et les captures relues pour la mise en page.

### Ce qui n'est PAS encore vérifié
- **Rien n'a encore tourné dans un vrai Maya 2022.** La logique Maya des nouveaux outils
  (Scene Doctor, Renamer, Texture Manager, Transform Tools, Checklists, Wetness) est écrite
  avec soin, mais elle doit être testée sur de vraies scènes. Ordre conseillé :
  1. Glisser-déposer l'installeur, ouvrir la toolbox, parcourir les catégories.
  2. Scene Doctor sur une scène importée (FBX), puis Ctrl+Z après « Tout réparer ».
  3. Texture Manager : colorspace AUTO sur un asset Substance.
  4. Wetness : sur un asset simple, IPR Arnold, puis Mouiller / Sécher.
  5. Les outils intégrés : comportement identique aux scripts d'origine.
- **Wetness** : les noms d'attributs `aiStateVector.outValueY` et `aiNoise.coordSpace`
  sont ceux de MtoA 5 (Maya 2022), à confirmer au premier test. Si `outValueY`
  n'existe pas, l'outil le signale et met des flaques partout.

### Pistes (par priorité)
1. **Builder « un mesh = un jeu de textures Substance »** (`<Mat>_MESH`), comme les
   scripts de `hello.txt`, en mode supplémentaire de l'Arnold Texture Builder.
2. **OSL** (voir `docs/OSL.md`) : outil « Anti-tiling » avec randomUVW si le test est concluant.
3. **Wetness v2** : normale aplatie dans les flaques, masque peint par vertex color,
   gouttes / ripples animés sur les flaques.
4. **Thumb Cam** : intégrer pour de bon les patchs v1.5 dans le code (aujourd'hui ils
   s'appliquent par-dessus la v1.4).
5. Scene Doctor : contrôles UV sets vides, lamina / non-manifold (optionnel, coûteux),
   textures non `.tx`.
6. Place Decals / Cables (ancienne toolbox) si le besoin revient en set dress.

---

## Modèle pour les prochaines entrées

```
## AAAA-MM-JJ - vX.Y.Z : titre court
### Fait
### Décidé (et pourquoi)
### Testé dans Maya
### À faire
```
