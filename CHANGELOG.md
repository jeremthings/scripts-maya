# Changelog

Format : [version] - date. Sections : Ajouté / Modifié / Corrigé / Retiré.
Versionnement : voir docs/CONVENTIONS.md.

## [0.38.2] - 2026-12-09

### Ajouté
- Grunge : les vitres d'un asset (shaders glass / window / verre / vitre / pare-brise, ou transparents) sont
  sautées ; le cadre (WindowFrame) reste sali. ⋯ > « Grunge aussi sur les vitres » pour les inclure.
- Grunge : si un shader a déjà du grunge, question Remplacer / Ajouter par-dessus / Annuler.

### Corrigé
- Grunge : un matériau intelligent qui ne tient pas dans les 7 couches n'est plus posé à moitié (shader sauté
  entier, avec la raison) ; cause du « déjà 7 couches » après plusieurs AJOUTER.

## [0.38.1] - 2026-12-09

### Ajouté
- Exemples : « Grunge : murs de briques enduits » (jusqu'ici seulement dans Grunge > ⋯ > Banc d'essai).

## [0.38.0] - 2026-12-09

### Ajouté
- Grunge : **displacement** suivi par les couches : une pile aiLayerFloat s'insère avant le displacementShader du
  shading group ; l'Enduit y pose son niveau avec LE MÊME masque que sa couleur et sa normale (tout coïncide).
- Grunge : **normales cohérentes** : l'Enduit et la Mousse effacent la normale du dessous (normal map, bump) sous
  leur masque, puis ajoutent leur propre relief ; la chaîne de normales suit l'ordre des couches (▲ ▼ compris).
- Grunge : carte de hauteur posée sur les **UV de ta texture** (place2d retrouvé) : elle tombe pile sur tes
  briques ; triplanaire si ta texture n'a pas d'UV.
- Grunge : réglage **Pente (dépôts)** pour la Poussière et la Mousse (masque lu sur la normale : 0 = le dessus
  seul, 1 = descend sur les côtés) ; les curseurs sans effet sur une couche sont grisés.
- Grunge : matériau intelligent **Intempéries (weathering)** : poussière vers le ciel, coulures, crasse, arêtes
  usées, terre au pied.
- Banc d'essai et Exemples : **« Enduit sur tous les types de shader »** (albédo, + bump, + normal map, +
  displacement, normal map + displacement, normal map générée par la toolbox) et **« Intempéries »** (un asset
  dehors en 3 dosages, la poussière en 3 pentes).

### Modifié
- Grunge : emplacements vides des piles éteints dès leur création ; retirer une couche fait descendre TOUS les
  emplacements du dessus.

### Corrigé
- Grunge : le relief d'une couche ne court-circuite plus le bump posé AU-DESSUS par un autre outil (flaques de
  Wetness).

## [0.37.0] - 2026-12-09

### Modifié
- Grunge v0.2 : les couches passent en **layers RGBA** : par shader, un aiLayerRgba (couleur) et deux
  aiLayerFloat (rugosité, métal) ; l'original de l'artiste en emplacement 1, une couche par emplacement. Monter /
  descendre une couche échange des branchements (aucun nœud recréé, plus sûr en IPR). Salissures : mode multiply
  du layer. Crasse : occlusion et courbure partagées avec les autres couches (plus léger). Les couches de
  l'ancien format sont relues, et converties au premier ajout (ou ⋯ > Convertir).
- Grunge : l'aperçu du masque passe par le shader (visible en IPR), comme Wetness.

### Ajouté
- Grunge : bouton « Cartes ▾ » : carte N&B perso (n'importe quelle texture noir et blanc, grunge map) qui
  découpe le masque d'une couche ; texture couleur à la place de la couleur unie (double texture mélangée par le
  masque) ; carte de hauteur du matériau du dessous. Projection triplanaire (sans UV), repère objet.
- Grunge : couche « Enduit (par-dessus) » : mélange par HAUTEUR, l'enduit remplit d'abord les creux (joints,
  briques en retrait) avec un bord net et un relief d'épaisseur ; matériau intelligent « Mur enduit ».
- Grunge : banc d'essai « Murs de briques enduits » (3 dosages) avec textures de briques, carte de hauteur et
  enduit générées par la toolbox.

### Corrigé
- Banc d'essai : noms de nœuds sans accent (Maya les refuse).

## [0.36.8] - 2026-12-09

### Ajouté
- Grunge : banc d'essai « sol + cube » en trois scènes (Exemples, et ⋯ de la fenêtre Grunge) : une station par
  couche (9), une par matériau intelligent (8), ou 6 stations vierges. Chaque station : une dalle et un cube
  texturés, le cube posé et tourné (arêtes, creux, dessus, pied, contact au sol), la couche sur les deux, une
  caméra (cam_…) ; vue d'ensemble, ciel et soleil. Ta scène : question Sauver / Ne pas sauver / Annuler avant.

## [0.36.7] - 2026-12-09

### Ajouté
- Wetness : case « Relief dans les flaques (sur la sélection) », décochée par défaut : le relief ne vient que des
  flaques, donc seulement sur les faces tournées vers le haut ; tes assets restent sans bump. Curseur « Force du
  relief ». S'applique aux objets mouillés sélectionnés et à ceux que tu mouilles ensuite.
- Wetness : rangée « Météo » de boutons : Rosée du matin, Bruine, Pluie fine, Averse, Orage, Après la pluie, Sol
  détrempé ; un clic règle tout (curseurs, calques), la météo choisie reste allumée. 4 nouvelles météos
  réalistes (Rosée du matin, Pluie fine, Orage, Sol détrempé) ; les anciennes inchangées.
- Wetness : aperçu « Couleurs » du masque : rouge = taches, vert = coulures, bleu = flaques.
- Exemple Wetness : relief des flaques sur le sol (pas sur le cube) et calque d'occlusion « Contact au sol »
  (l'eau stagne au pied du cube).

### Corrigé
- Wetness : l'aperçu du masque ne se voyait pas dans l'IPR (il changeait le shading group, que l'IPR ne recharge
  pas toujours). Il passe maintenant par le shader lui-même (émission = masque, le reste éteint le temps de
  l'aperçu), puis tout est remis exactement.

## [0.36.6] - 2026-12-08

### Ajouté
- Grunge : trois variations de bruit pour TOUTES les couches : grandes taches (4x plus grand), moyennes, petits
  détails (4x plus fin), chacune dosée par son curseur (une seule ligne « Variations »).

### Modifié
- Grunge, Crasse (occlusion) et Saleté : elles SALISSENT ta texture (texture x teinte, bouton Couleur) au lieu de
  la remplacer par un aplat presque noir. Teintes par défaut plus douces ; crasse moins étendue (portée 10 cm).
  Les couches déjà posées gardent leur ancien rendu (Retirer puis reposer pour le nouveau).

## [0.36.5] - 2026-12-08

### Ajouté
- Grunge : couche « Crasse (occlusion) » : occlusion ambiante + creux, cassée par le bruit, noir sali et mat ;
  portée = jusqu'où l'occlusion cherche. Matériau intelligent « Sali (occlusion) » pour la poser en un clic.

### Corrigé
- Grunge, Retirer : supprimait aussi les nœuds PARTAGÉS (normale, position, préparation) encore utilisés par
  les autres couches, qui se retrouvaient débranchées. Seuls les nœuds de la couche retirée partent ; les
  partagés ne partent que quand plus aucune couche ne les lit.
- Grunge, Retirer : la couche est débranchée avant que ses nœuds soient supprimés (l'IPR ne lit plus un graphe à
  moitié détruit) ; piste du crash sur Ctrl+Z, à confirmer dans Maya.
- Grunge : après Ctrl+Z / Ctrl+Y, la liste des couches se relit (elle restait périmée tant que la sélection ne
  changeait pas).

## [0.36.4] - 2026-12-08

### Ajouté
- Asset propre : case « Tout dans un seul fichier ». Plusieurs assets sélectionnés -> UN fichier : rangés sous
  un groupe, chacun à sa place par rapport aux autres (rotations gardées), l'ensemble posé en 0,0,0 et nettoyé
  comme d'habitude ; la scène ne bouge pas. Nom deviné (groupe parent commun, sinon « Assets_<n> »),
  modifiable d'un double-clic, jamais d'écrasement. Même réglage dans l'étape de recette.

## [0.36.3] - 2026-12-08

### Ajouté
- Asset propre : « Rotation à garder : X / Y / Z » (X coché par défaut, pour les assets Sketchfab couchés à -90 en
  X) ; les autres axes sont remis à 0 dans le fichier. Colonne « Rotation » dans le tableau (rotation actuelle de
  chaque asset, et ce qui partira dans le fichier en infobulle). Même réglage dans l'étape de recette.
- Barre du haut : bouton « Origine » ajouté (une fois) à ta barre, après « Piv. bas ».

### Corrigé
- Origine : bougeait le pivot mais pas l'objet quand le translate était verrouillé (ou refusé par Maya). L'objet
  est maintenant vraiment déplacé (verrou retiré le temps du clic puis remis, 2e méthode si besoin), le pivot
  est vérifié en 0,0,0 (transforms freezés ou groupe tourné compris), et l'outil dit sinon pourquoi (contraint,
  animé).
- Origine : un objet sélectionné avec son groupe était déplacé deux fois.

### Retiré
- Asset propre : la case « Remettre droit » (remplacée par « Rotation à garder » ; l'ancien réglage décoché =
  toutes les rotations gardées).

## [0.36.2] - 2026-12-08

### Ajouté
- Asset propre : choisir le nom du fichier (double-clic sur le nom dans le tableau ; vidé = nom de l'asset).

### Corrigé
- Asset propre (fenêtre et recette) : un fichier qui existait déjà dans le dossier était ÉCRASÉ (deux assets
  de même nom d'un export à l'autre). Il ne l'est plus jamais par défaut : nom suivant libre (Rock_grp_2.ma),
  dit dans le tableau et la ligne de statut. Écraser = option dans ⋯ (et dans l'étape de recette).

## [0.36.1] - 2026-12-08

### Corrigé
- Recette « Asset propre pour export » : sans dossier, elle s'arrêtait (« aucun dossier d'export »). Elle ouvre
  maintenant le sélecteur de dossiers (au dossier de la scène), puis retient le choix : les fois suivantes, plus
  aucune question. Même dossier et mêmes récents ▾ que la fenêtre Asset propre.
- Save +1 (bouton et étape de recette) sur une scène jamais sauvée : après « Enregistrer sous », la recette
  continue au lieu de s'arrêter.
- Recettes : l'étape Export par Asset demande le dossier au lieu de s'arrêter.
- Recettes : l'étape Smart Assign « seulement dans la sélection » assignait toute la scène quand rien n'était
  sélectionné : elle est maintenant sautée, avec un message.
- Recettes : lancée sans sélection, une recette dont une étape passerait sur TOUTE la scène (Noms propres,
  Nomenclature, StandIns) demande d'abord confirmation.
- Crash Test : « Sauver » puis « Enregistrer sous » annulé ouvrait quand même une scène neuve (scène perdue) :
  plus rien n'est fait.
- Grunge : fermer la fenêtre en plein glissé de curseur laissait un bloc d'annulation ouvert (Ctrl+Z perturbé).
- Texture Builder : TESTER / CONSTRUIRE sans dossier ouvrent le sélecteur au lieu de bloquer.
- Anti-tiling : Arnold est chargé tout seul au lieu de « charge Arnold d'abord ».
- Labos Grunge (vitrine, perfs) : ils ouvraient une scène neuve SANS demander (scène non sauvée perdue) ; ils
  demandent maintenant Sauver / Ne pas sauver / Annuler, et Annuler ne fait plus planter le labo.
- Exemples : ouvrir un exemple par script refuse de jeter une scène modifiée (la fenêtre demandait déjà).
- Checklists, StandIn Tools : un fichier verrouillé à supprimer ne fait plus planter l'outil.

### Ajouté (outils de développement)
- `dev/audit_code.py` : audit de sécurité du code lancé par check.py (12 règles : perte de scène, Ctrl+Z,
  sélection vide, scriptJobs, fichiers, recettes qui bloquent, statuts, pièges Python), chaque défaut avec son
  remède, et un auto-test qui vérifie que chaque règle voit encore son bug. Skill `audit-securite` (méthode).

## [0.36.0] - 2026-12-08

### Ajouté
- Enchaînements : fil animé, une borne par étape, allumée pendant le lancement (vert / orange / rouge),
  puis une impulsion court jusqu'à la dernière étape faite.

### Corrigé
- Rapport Grunge : la vérification des nœuds Arnold ne laisse plus de traces dans l'historique d'annulation.
- Fil : un lancement arrêté avant la 1re étape ne fait plus courir l'impulsion jusqu'au bout.

## [0.35.0] - 2026-12-08

### Ajouté
- Grunge : « Rapport… » (et ⋯ > Rapport pour Claude) : un dossier + zip avec versions Maya / MtoA, nœuds et
  attributs Arnold vérifiés, couches et réglages des shaders sélectionnés, liens cassés, rendu de la vue et son
  temps, masques des couches en option, dernier labo de perfs, ta note. Texte copié dans le presse-papiers.

### Modifié
- Labo grunge_perf : le tableau est aussi gardé pour le rapport.
- Grunge : les nœuds partagés (normale, position, préparation) sont retrouvés comme la courbure.

## [0.34.0] - 2026-12-08

### Ajouté
- Labo : fil animé SCRIPT → SCÈNE qui s'allume quand un script a tourné (vert / rouge), et réglage
  Paramètres > Interface > Animations.
- Asset propre (Pipeline, 🧪) : l'asset ou le groupe sélectionné sort en fichier .ma / .mb propre (posé en 0,0,0,
  pivot en bas ou au centre, remis droit, freeze, historique supprimé, noms et nomenclature, groupes vides
  retirés, shaders et textures gardés, option : textures copiées à côté). Tout se fait sur une copie : la scène
  ne bouge pas, et la ligne de statut confirme que l'original n'a pas bougé.
- Enchaînements : étape « Asset propre : exporter la sélection » et recette « Asset propre pour export ».
- Enchaînements : « Scene Doctor : tout réparer (sûr) » peut se limiter à la sélection.
- Barre du haut : menu « Recettes ▾ » (toutes les recettes, un clic = lancée sur la sélection, sans fenêtre) ;
  une recette s'épingle comme bouton de la barre (menu Recettes ▾ > Épingler, ou bouton « 📌 Épingler dans la
  barre » d'Enchaînements).

### Modifié
- Scene Doctor : limité par défaut à la sélection et ses enfants (rien de sélectionné = toute la scène) ; les
  textures (introuvables, colorspaces, .tx) et la nomenclature suivent aussi la sélection. La case est retenue.

- Asset propre : namespaces retirés du fichier aussi pour les shaders, SG et leur réseau (file, place2d...) ;
  la scène garde les siens.

### Corrigé
- Scene Doctor : la portée « sélection » d'une analyse ne s'applique plus ensuite, par erreur, à la Checklist
  ou aux Enchaînements.
- Export par Asset : ne lance plus « Optimize Scene Size » sur toute la scène sans prévenir (supprimait les
  shaders non assignés, cassait les aperçus Shader Preview / Thumb Cam) : option dans ⋯, décochée.
- Export par Asset : un export = un seul Ctrl+Z (les chemins de textures passés en absolu se défont).
- Shader Preview : coloriser / remettre les shaders = un seul Ctrl+Z.

## [0.33.0] - 2026-12-08

### Ajouté
- Grunge (Shading, paquet `jerem_grunge` à côté de la toolbox) : matériaux intelligents et couches
  (usure, rouille, saleté, poussière, mousse, coulures, terre, taches) posés par-dessus le shader existant,
  dosage, ordre, aperçu du masque, Préparer l'asset (colorSet).
- Labos `grunge_perf.py` et `grunge_couches.py`.
- docs/GRUNGE.md ; skills `labo-maya` et `ui-toolbox`.

### Modifié
- Blender : le script d'extraction demande le dossier d'export.
- Réinstaller recharge aussi `jerem_grunge`.
- Glass_ShopWindowSticker : noms neutres (textures à rebrancher).

## [0.32.0] - 2026-12-07

### Ajouté
- Fog 3D : ANIMER LES FOGS (vitesse au hasard, décalage, seed ; sélection, groupes ou toute la scène),
  Direction, Reprendre mes fluides (ton fog_procedural.ma importé).
- Brume 3D (Labo) : décalage et direction, animée par Fog 3D.
- Fog Card : réglage « Lumière de la scène ».
- Fog Card : ⋯ > Timeline plus fluide.

### Modifié
- Curseurs contrastés dans toute la toolbox.
- Fog Card : l'animation ne recalcule plus que le mouvement à chaque image (timeline fluide).

### Corrigé
- Fog Card / Fog 3D : un objet verrouillé n'arrête plus tout le clic.

## [0.31.1] - 2026-12-07

### Corrigé
- Fog Card : deux cartes de même nom dans deux groupes ne bougent plus en même temps.
- Fog Card : une sélection sans carte n'anime plus toute la scène.
- Fog Card : relecture des cartes protégée contre les erreurs ; plus de ralenti avec un gros groupe sélectionné.

### Modifié
- Fog Card : ANIMER suit la case « toutes les cartes de la scène » ; message clair pour les cartes d'un
  ancien outil.

## [0.31.0] - 2026-12-07

### Ajouté
- Fog Card : [ANIMER LES CARTES] anime d'un coup les cartes sélectionnées, d'un groupe ou de toute la scène,
  avec une vitesse au hasard entre deux bornes et un décalage dans le temps par carte (seed).
- Fog Card : Direction du mouvement (↑ → ↓ ← ou un angle).
- Fog Card : [Convertir en fog cards] pour des planes posés à la main.
- Fog Card : case « Régler toutes les cartes de la scène ».

### Modifié
- Fog Card : les cartes sont aussi trouvées dans les groupes sélectionnés.

## [0.30.0] - 2026-12-07

### Ajouté
- Fog 3D (Lighting) : le fog procédural de Jérémie (fluide texturé) posé en un clic, quelques réglages,
  exemple « forêt dans la brume ».
- Labo : démo « Brume 3D » (volumes Arnold + densité en OSL), réglée pour la qualité.

### Modifié
- Fog Card : le dossier de textures peut être choisi directement (ou son parent).

## [0.29.0] - 2026-12-07

### Ajouté
- Fog Card (Lighting) : l'outil EasyFogMaya 1.7 de Jérémie, moteur intact, fenêtre simplifiée (forme, créer,
  Couleur, Densité, Relief, Animation, Vitesse, Bruit). Textures de secours générées. Exemple « nappes de
  brume dans un sous-bois ».

### Modifié
- Fog Card : émission 0.1 par défaut (la nappe vit de l'éclairage de la scène) ; lumières dans la brume,
  industries et lueur retirées.

## [0.28.0] - 2026-12-07

### Ajouté
- Exemples : « Wetness : un sol et un cube sous la pluie » (preset Averse, ciel + soleil à contre-jour,
  exemple_cam, réglages de rendu propres). Aussi en Python : `wetness.build_example()`.

## [0.27.1] - 2026-12-07

### Corrigé
- Rapport de modifs : Maya de fond sans userSetup, ouverture tolérante, temps limite, erreur de lancement gérée,
  mesh vide.
- Enchaînements : un script peut importer les fichiers de son dossier ; Fin de journée ne bloque plus sur une
  texture manquante.
- Wetness et Thumb Cam : curseurs qui relisent leur valeur ; Wetness : un glissé = un seul Ctrl+Z, erreurs
  affichées.

## [0.27.0] - 2026-12-07

### Ajouté
- **Rapport de modifs** (Pipeline) : ce qui a changé entre ta scène et une version d'avant (objets, déplacements,
  topologie, shaders, textures, lumières, caméras, références, rendu), trié, filtrable, exportable en HTML.
- Render Layers : **règles** par layer (motif -> état), écrites en collections Render Setup à motif : les objets
  ajoutés plus tard suivent tout seuls. Panneau Règles, « + Ma sélection » devine le motif.
- Enchaînements : étape **Mon script** (.py / .mel), menu Mes scripts, glisser-déposer, ▶ Tester l'étape,
  pastilles de résultat ; étapes Breakup Edges et Rapport de modifs ; 4 recettes ; 3 scripts exemples.
- Breakup Edges : **Voir le masque** (noir / blanc dans l'IPR), Voir en IPR, relecture des valeurs, diagnostic.

### Corrigé
- Breakup Edges : les curseurs relisent la valeur du widget (réglage en direct qui ne passait pas) et chaque
  réglage est vérifié sur les noeuds.

## [0.26.1] - 2026-12-07

### Corrigé
- Breakup Edges : réglage en direct sur un shader dupliqué ou renommé (réseau retrouvé par ses branchements,
  plus par son nom) ; plus besoin de recliquer AJOUTER.
- Breakup Edges : la barre d'état dit pourquoi rien ne bouge (pas encore de breakup, ou l'erreur) au lieu de
  rester muette.

## [0.26.0] - 2026-12-07

### Ajouté
- Breakup Edges : **Mix** optionnel (case à cocher) : un curseur 0 → 1 qui dose tout l'effet (intensité et
  arrondi) sans perdre tes réglages ; à 0, plus d'effet mais le réseau reste.
- Breakup Edges : en sélectionnant un mesh, **son preset est surligné** (Léger / Moyen / Abîmé), sinon
  « Réglages perso ».

### Modifié
- Breakup Edges : bouger un curseur ne change que ce réglage sur chaque shader sélectionné (les autres
  gardent leurs propres valeurs).

### Corrigé
- Breakup Edges : un glissé de curseur = un seul Ctrl+Z (avant : une annulation par pas).

## [0.25.1] - 2026-12-07

### Ajouté
- Exemple **Breakup Edges : bâtiment + cube** (Pipeline > Exemples) : un bâtiment dont toutes les pièces
  partagent UN shader avec le breakup de ton fichier (préréglage Moyen), un cube à côté parti de lambert1
  (shader créé par l'outil), sol, ciel, soleil et caméra exemple_cam.

### Modifié
- Breakup Edges : le shader créé pour un objet `xxx_geo` s'appelle `xxx_SH` (suffixe _geo retiré).
- Breakup Edges : un shader de mélange (aiMixShader, aiLayerShader...) reçoit le breakup sur les shaders qu'il
  mélange ; un shader sans normale ou verrouillé est signalé (barre d'état + Script Editor) au lieu d'être
  sauté en silence.

## [0.25.0] - 2026-12-07

### Ajouté
- **Breakup Edges** (Shading) : usure d'arêtes procédurale ajoutée à un shader existant ou créé pour l'occasion,
  reprise de ton breakup_edges.ma (courbure + bruits + bump + arêtes arrondies). Ta normal map est gardée
  dessous ; préréglages Léger / Moyen / Abîmé ; curseurs en cm réglés en direct ; Retirer remet la normale.

## [0.24.0] - 2026-12-07

### Modifié
- **Render Passes devient Render Layers**, simplifié : un tableau (ta hiérarchie × TES layers, quels que soient
  leurs noms), une case = un clic, un bouton APPLIQUER. Clic sur un layer = l'afficher dans Maya, clic droit =
  rendu oui / non, retirer les collections JTB_, supprimer. + Layer : vide, tout visible, tout clay, tout matte.
- **Lecture fidèle** : l'outil affiche chaque layer et lit ce que Maya applique vraiment (membres, visibility,
  primaryVisibility, castsShadows, aiMatte, shader), puis revient sur ton layer.
- **APPLIQUER vérifie** : relecture après écriture, les cases qui n'ont pas pris restent ✎ et sont listées.
- L'ancienne version reste dans ⋯ > Ancienne version.

### Corrigé
- APPLIQUER : `staticSelection.set()` n'existe pas dans Maya 2022 (c'est `add()`) ; les collections étaient
  remplies par nom court et pouvaient viser d'autres objets (aussi corrigé dans l'ancienne version).

## [0.23.0] - 2026-12-07

### Modifié
- **Passage Qt terminé** : les 4 dernières grandes fenêtres Maya passent au gabarit Toolbox (même moteur,
  l'ancienne fenêtre reste dans ⋯ > Ancienne fenêtre) :
  - **SetDress Organizer** : carte cible + verrou, onglets SetDress / Lighting, options mémorisées, journal ;
  - **Thumb Cam** : onglets Caméra / Lumières / Sortie / Batch-Turntable, curseurs + champs, tous les
    réglages mémorisés, couleur de fond cliquable ;
  - **Texture Builder** : s'ouvre sans demander de dossier, dossier mémorisé (récents ▾, glisser-déposer),
    liste colorée (émissif, verre, coulures) filtrable, cocher / décocher, compte rendu dans la fenêtre ;
  - **Material Unifier** : portée et dossier en haut, onglets Nettoyage / Construction avec compteurs,
    nom final modifiable (double-clic) et autres candidats au clic droit, compte rendu dans la fenêtre.
- **Crash Test** rangé dans **Labo 🧪** (banc d'essai de la toolbox).

### Ajouté
- Texture Builder : choix du mode si le shader existe (mettre à jour / reconstruire / ignorer).

## [0.22.0] - 2026-12-07

### Ajouté
- **Render Passes lit TES render layers** à l'ouverture (◇, en pointillés), et les modifie :
  - lecture fidèle : membres réels du layer (expressions, collections désactivées, solo), sous-collections
    shapes, overrides `aiMatte`, `primaryVisibility`, `visibility`, shader override (`aiShadowMatte` =
    attrape-ombres, autre shader = clay), `ignoreAtmosphere` / `ignoreMotionBlur`, AOV du layer ;
  - les overrides que le tableau ne range dans aucune case (`castsShadows`, `aiExposure`...) sont gardés et
    signalés par un point orange, détaillés au survol ;
  - les frères qui se comportent pareil sont regroupés (« blockers_wall ×8 »), un groupe de lumières est
    détaillé lumière par lumière ;
  - tes changements (✎, liseré pointillé) vont, à APPLIQUER, dans des collections `JTB_<état>` ajoutées à la
    fin du layer : tes collections ne sont jamais réécrites ; « Oublier mes changements » pour revenir ;
  - **+ Layer** (nouveau layer vide à ton nom), supprimer un layer (confirmé, Ctrl+Z), ↻ Relire ;
  - ⋯ > Copier le diagnostic Render Setup (ce que l'outil lit, dans le Script Editor).
- **État Clay** (◆, shader `aiStandardSurface` gris) et préréglages **Clay** et **Shadow catcher**, départs
  « Sélection en attrape-ombres » et « Tout en clay ».
- **Carte de la pass** sous les pastilles : ce que contient le layer en clair (visible, matte, lumières,
  atmosphère, AOV, overrides en plus).
- **Sets Maya** dans Render Passes : un set = une ligne avec tous ses membres (+ Sélection, Remplir > Mes sets) ;
  Suppr retire les lignes sélectionnées ; filtre des lignes.
- **Quick Sets** : Alt+clic = la sélection rejoint le set, clic molette = supprimer le set (Ctrl+Z), clic droit
  sur [+] ou ⋯ = prendre tes sets Maya existants.

### Modifié
- Render Passes : un clic de case ne redessine que la case (plus fluide) ; les infos de scène lentes sont lues à
  l'ouverture, à Relire et après APPLIQUER seulement. Touches 1 à 6.

### Retiré
- Render Passes : ⋯ > Importer les render layers (remplacé par la lecture automatique).

## [0.21.2] - 2026-12-07

### Ajouté
- **Licence MIT** (`LICENSE` à la racine), mentionnée dans le README et dans THIRD_PARTY.md.

## [0.21.1] - 2026-12-07

### Modifié
- Quick Sets (400 px au lieu de 460) et Model Check (620 px au lieu de 720) s'ouvrent moins hauts : moins
  de vide sous le contenu à l'ouverture (audit UI, remarque C4).

## [0.21.0] - 2026-12-07

### Ajouté
- **Render Passes : tes propres passes, plus vite.** Plus besoin de partir d'un préréglage :
  - ligne de création : un **nom** (vide = deviné depuis la sélection : `CHAR_grp` donne `CHAR`), un
    **départ** (tout visible ; sélection visible et reste en matte ou absent ; sélection en ombres
    seules ; tout absent ; copie de la pass en focus) et **+ Créer ma pass** (ou Entrée) ;
  - un objet sélectionné dans un groupe compte pour son groupe ; un élément inconnu est ajouté au tableau ;
  - clic droit sur une ligne : **Nouvelle pass : X seul** ;
  - **Modèles** (bouton discret) : les préréglages deviennent des points de départ facultatifs, avec
    **Générer** : une pass par lumière, une pass par élément ;
  - tableau vide : 2 étapes affichées pour démarrer.
- **Nouvel outil Exemples** (Pipeline) : des scènes de démonstration et leur démarche pas à pas,
  ouvertes depuis la toolbox : Render Passes sur TA scène (sans scène), Render Passes 9 cas Arnold,
  Brick Wall (coins, faces, mur freezé), scène reçue sale (Santé, Scene Doctor). Rien n'est imposé à tes
  fichiers : on te demande d'enregistrer avant d'ouvrir.

### Modifié
- Render Passes : « + Pass » remplacé par « + Créer ma pass » et le menu Modèles ; ⋯ mène aux Exemples.

## [0.20.0] - 2026-12-07

### Ajouté
- **Render Passes : réglages Arnold par pass.**
  - **Atmosphère** et **motion blur** : comme la scène, oui ou non. Override de `ignoreAtmosphere` /
    `ignoreMotionBlur` dans le layer.
  - **AOV** : tous, ou seulement ceux cochés, avec des groupes rapides Beauty seule, Lumière,
    Utilitaires, FX. Les AOV absents de la scène sont créés à l'application.
- **Nouvel état ▢ Attrape-ombres** : shader `aiShadowMatte`, pour une vraie passe d'ombres au sol.
- **StandIns** : un matte ajoute `overrideMatte`, un attrape-ombres ajoute `overrideShaders`, pour que le
  contenu du `.ass` suive vraiment.
- **Préréglages par niveau** :
  - Simples : Beauty, Personnages, Décor ;
  - Standards : Ombres, Atmosphère seule, Utilitaires ;
  - Complexes : Lumière solo, FX, Vide.
- **Alertes Arnold** : moteur pas sur Arnold, 0 ou plusieurs caméras renderable, StandIn dont le `.ass`
  est introuvable, atmosphère demandée sans `aiAtmosphereVolume`, attribut absent de MtoA, AOV à
  créer, attrape-ombres sans rien qui projette d'ombre.
- **Rendre la pass** : bascule sur le layer et lance le rendu.
- **Scène d'exemple** `exemple/render_passes/` :
  - un `.ma` avec 9 passes qui couvrent tous les cas ;
  - un StandIn `rochers.ass` ;
  - un brouillard et 6 AOV ;
  - une notice `LISEZMOI.md`.

  Sa parade, si le `.ma` s'ouvre mal : ⋯ > Créer la scène exemple, qui la construit dans Maya.
  `dev/gen_exemple_ma.py` génère la scène et vérifie sa forme dans check.py.

### Modifié
- Render Passes :
  - 5 états, touches 1 à 5 ;
  - les cases deviennent un simple symbole quand les colonnes sont étroites ;
  - le tableau grandit avec ses lignes ;
  - les pastilles portent leurs repères Arnold.

## [0.19.0] - 2026-12-07

### Ajouté
- **Render Passes 🧪** (Lighting) : les render layers en un tableau coloré, éléments × passes.
  - **Une case = un état** : ● Visible, ◐ Matte (aiMatte), ◌ Ombres seules (primaryVisibility 0),
    · Absent. Un clic passe à l'état suivant ; touches 1 à 4 ou légende pour plusieurs cases.
  - **Passes préréglées** : Beauty, Personnages, Décor, Vide. On peut dupliquer, renommer, colorer,
    déplacer, couper le rendu d'une pass, ou remplir une ligne ou une colonne.
  - **Alertes en direct** : élément rendu nulle part, pass vide, pass sans lumière (rendu noir), deux
    passes identiques, élément disparu de la scène.
  - **APPLIQUER** crée un layer `rp_<pass>` par pass. Réappliquer remplace seulement ces layers-là ;
    tes layers faits à la main ne sont jamais touchés. On peut aussi importer les layers existants, et
    voir une pass dans le viewport.
  - Le tableau est enregistré dans la scène (nœud `JTB_renderPasses`).
- **Brick Wall : harpage des coins.** Deux murs ou deux faces qui se touchent s'imbriquent un rang sur
  deux, et les rangs restent alignés d'un mur à l'autre. Ça marche avec tous les appareils, en faces
  comme en blocs, et même contre un pignon. Option ⋯ « Harpage des coins ».

### Corrigé
- **Brick Wall, problèmes de scène :**
  - un groupe sélectionné donne un mur par objet du groupe (avant : une seule grosse boîte) ;
  - un mur tourné puis freezé retrouve son orientation (avant : boîte du monde, de travers) ;
  - une façade en plusieurs faces du même plan donne un seul appareil continu (avant : une couture à
    chaque face) ;
  - une shape sélectionnée est acceptée ;
  - les faces plus étroites qu'une brique sont signalées ;
  - une source supprimée donne un message clair.

## [0.18.2] - 2026-12-07

### Corrigé
- **Brick Wall : Ctrl+Z retire tout le mur.** Le mesh créé par l'API Maya restait après un Ctrl+Z ; il
  est désormais créé directement sous un transform `cmds`, donc annulable.
- **Brick Wall en mode faces** : l'objet n'est plus caché (il sert de mortier) et les briques sont posées
  4 mm devant la face, au lieu de s'enfoncer dedans. 🎲 Nouveau tirage marche aussi sur un mur fait
  avec des faces.
- **« Ouvrir le dossier »** (Scene Setup, Labo, Save +1) : un dossier absent ou un explorateur
  introuvable donne un message clair, jamais une erreur Python.
- Scene Setup : création de la hiérarchie plus robuste si Maya renvoie un nom inattendu.

### Ajouté
- **Garde-fou mur géant** : au-delà de 150 000 briques (4 000 avec des briques sculptées), Brick Wall
  demande confirmation, avec le nombre estimé et l'unité de la scène. Toute erreur pendant la
  construction est affichée dans la barre, et un Ctrl+Z nettoie ce qui a été créé.
- `dev/monkey_ui.py` : test « singe » qui clique les 500 boutons, listes, onglets et menus ⋯ de toutes
  les fenêtres et signale toute erreur Python. Il est lancé par `dev/check.py`.

### Modifié
- Nettoyage : imports inutiles retirés (pyflakes).

## [0.18.1] - 2026-12-07

### Corrigé
- **Save +1 reconnaît toutes les conventions de version** et garde le nombre de chiffres :
  - avec un v : `_v003`, `_V0012`, `.v01` ;
  - version au début ou au milieu : `v003_shot`, `shot_v003_lighting` ;
  - sans v : `shot_0001`, `shot.001`, `shot-12`.

  Avant, seul `_vNNN` en fin de nom était reconnu : `shot_0001` devenait `shot_0001_v001`.

### Ajouté
- Journal des améliorations publié en page lisible, en mode nuit, avec la frise des 32 itérations.

## [0.18.0] - 2026-12-07

### Ajouté
- **Brick Wall** (Modeling & UV) : n'importe quel objet ou face devient un mur de briques réaliste.
  - **Entrées.** Un objet donne un mur plein, avec 2 parements si le mur est épais. Des faces donnent un
    panneau par face, dont les rangs sont taillés au contour (pignon, tour de fenêtre).
  - **Appareils.** Panneresse ½ et ⅓, anglais, flamand, empilé. Briques FR, UK, US, romaine, pavé,
    parpaing ou sur mesure.
  - **Réalisme.** Les joints s'ajustent pour que les rangs tombent juste, les bords sont coupés comme
    sur un chantier, et un curseur « Usure » règle tailles, angles et saillies.
  - **Briques abîmées ou manquantes, mortier en retrait.**
  - **Arnold.** Un seul mesh rapide, avec UV décalés par brique et un color set `brickData` pour un
    aiUserDataColor.
  - **Tes briques sculptées.** Elles peuvent remplacer les blocs (instances au hasard, retournées à 180°).
  - **Houdini.** Export `.json` des points (P, orient, scale, variant, tint, damaged) et code du Python
    SOP à copier. Recette : `docs/HOUDINI_BRIQUES.md`.
- **Étagère : 7 boutons.** Toolbox, Modeling, Assign+, Santé, Save +1, Ingest, Brick Wall.
  Paramètres > Interface > « Remettre les boutons d'étagère » les repose sans toucher aux tiens.
- **Audit UI/UX automatique** `dev/audit_ui.py`, branché sur `check.py`. Une vingtaine de
  vérifications sur chaque fenêtre, chaque onglet, et la fenêtre principale à 640 et 420 px.
- **Fenêtre principale en dock étroit** (moins de 560 px) :
  - barre latérale en icônes, titre masqué, barre d'actions en icônes ;
  - catégories de l'Accueil sur une colonne.

### Corrigé
- **Entrée dans un champ texte ouvrait l'aide** de l'outil (14 fenêtres : Renamer, Checklists,
  Quick Sets, filtres...). Plus aucun bouton n'est déclenché par Entrée.
- **Champs écrasés** dans Grid Fill, NGon Fixer, UV Straighten, Light Tools et Renamer : la fenêtre
  s'agrandit à l'ouverture quand ses textes en ont besoin.
- **Cartes de la toolbox** : la description était rognée (ex. Ingest), elle s'affiche maintenant en
  entier. Dans un dock étroit, les cartes ne sont plus coupées à droite.
- **Paramètres** : les règles de nomenclature étaient coupées à droite, et les champs du tableau
  trop serrés.
- **Contraste** : les textes discrets sur les cartes passent la norme AA. Libellés en français
  (« Remise à zéro T/R/S »).
- **Wetness** : les boutons de valeur conseillée affichent « ↺ 0.8 ».

## [0.17.0] - 2026-12-07

### Ajouté
- **La toolbox apprend de ton usage** (feuille de route UX, phase 4). Tout reste local : un fichier
  d'environ 4 Ko, une ligne par outil, jamais envoyé.
  - Les outils pas ouverts depuis 30 jours se rangent dans « Rarement utilisés », replié en bas de leur
    catégorie. Favoris et épingles ne sont jamais rangés, et rien ne bouge le premier mois.
  - L'Accueil propose d'épingler les outils que tu ouvres souvent (5 fois ou plus).
  - Paramètres > Interface : couper le compteur, ne jamais ranger, effacer les statistiques.
- **Recherche métier** : « canette » → Combiner, « reste gris » → Assign+, « trou » → Grid Fill,
  « se répète » → Anti-tiling... Les résultats sont classés par nom, puis par usage.
- **Aperçu interactif** `docs/apercu_interface.html` : la toolbox dans un navigateur, hors ligne.
  Survols, aide, menus, épingles, recherche et vraies fenêtres. Il est régénéré par `gen_docs.py`.
- « ⋯ » devient « ⋯• » (orange) quand une option n'est pas réglée comme d'habitude.

### Modifié
- Entrée dans la recherche ouvre exactement le premier résultat affiché. Avant, ce n'était pas
  toujours le même : les deux ne cherchaient pas dans les mêmes champs.
- TX Converter propose le dossier sourceimages du projet quand aucun dossier n'est retenu.
- Export par Asset retient le tri et le filtre.
- Barre d'actions : au-delà de 8 épingles, icônes seules (le nom reste en infobulle).

## [0.16.0] - 2026-12-07

### Ajouté
- **Gabarit unique des fenêtres** : sous le nom de chaque outil, la question à laquelle il répond
  (« Est-ce que ce modèle est livrable ? »). Un bouton **⋯** en en-tête range les réglages rares,
  les presets, l'import / export et les rapports.
- **Assign+ à onglets** : Sélection · Par nom / UDIM (Smart Assign) · Bibliothèque (Shader Library).
  C'est la porte unique pour mettre un shader ; la fenêtre retient le dernier onglet.
- **Clic molette sur une carte** : l'épingle dans la barre d'actions (ou la retire).
- **Paramètres > Gestes rapides** : Combiner peut garder le pivot du 1er objet sélectionné.

### Modifié
- **En Qt, au gabarit** (même moteur, l'ancienne fenêtre reste appelable) : Color Tags, Asset Layout,
  Roughness Gamma, Shader Split Preview, Group per Asset, Light Scatter, TX Converter, Export par Asset.
  - Light Scatter : 8 réglages visibles, le reste replié, tout mémorisé d'une fois sur l'autre.
  - Group per Asset : tout le passage tient dans un seul Ctrl+Z.
  - Roughness Gamma : le curseur s'applique quand on le relâche (un geste = un Ctrl+Z).
- Passent dans **⋯** :
  - Model Check : profils et rapport ;
  - Checklists, Path Mapper, Enchaînements : import / export JSON ;
  - Assign+ : options et réparations.
- Smart Assign et Shader Library n'ont plus de carte dans Shading. Ils restent trouvables par la
  recherche, épinglables, et les étagères existantes marchent.
- Les fenêtres Maya habillées (SetDress Organizer, Thumb Cam, Texture Builder, Material Unifier)
  affichent aussi la question en tête.

## [0.15.1] - 2026-12-07

### Modifié
- **Lisibilité, contrastes WCAG AA** : tous les textes atteignent au moins 4.5:1 sur le fond et sur
  les cartes. La méthode vient du skill « palette de couleurs » apporté par Jérémie.
  - Textes atténués : #A8A8A8 -> #BDBDBD.
  - Textes discrets (aides, rubriques, légendes) : #7A7A7A -> #A0A0A0. Avant, ils étaient à 2.5-3.3:1.
  - Rouge « erreur » plus clair : il passait sous 4:1 sur les cartes.
  - Gros bouton (VÉRIFIER, IMPORTER...) : le dégradé est plus profond. Le texte blanc était à
    2.3:1, il est maintenant à 5:1.
- **Icônes testées à 16 px** (règle du skill « favicon ») : Santé (cœur + coche), X-Ray (arêtes
  cachées en pointillés) et Origine (mire) sont simplifiées.

### Ajouté
- `style.contrast()` et un test `check.py` : une couleur de texte trop faible fait échouer la
  vérification.

## [0.15.0] - 2026-12-07

### Ajouté
- **Pastille Santé** dans l'en-tête (Santé ✔ / ● n / ✖ n) :
  - elle passe par 8 contrôles rapides avec un plafond d'une seconde, donc jamais de gel ;
  - elle se recalcule à l'ouverture, à la sauvegarde et à chaque nouvelle scène ;
  - elle se coupe dans Paramètres > Interface.
- **Fenêtre Santé**, au design de Model Check :
  - un verdict, trois compteurs et une carte par problème, avec Voir / Corriger / → outil ;
  - « Corriger le sûr » ;
  - trois portes « Aller plus loin » : Scene Doctor, Model Check et Checklists.
- **Barre d'actions épinglable** : tes gestes dans la barre, le reste dans Maya ▾, Vue ▾ et Plus ▾.
  On épingle ou retire depuis chaque menu, par clic droit sur un bouton ou sur une carte.
- **Accueil** : favoris, récents (8) et tuiles de catégories. La toolbox s'ouvre dessus.
- **Barre de chargement** fine dans les fenêtres d'outils : elle montre l'avancement et ce qui est
  en cours de contrôle (Santé, Model Check mesh par mesh, Scene Doctor contrôle par contrôle).

### Modifié
- Les trois bandeaux (actions, MAYA, VUE) deviennent **une seule barre**. Tout reste accessible.
- Le bandeau SETS n'apparaît que s'il existe des sets.
- Les actions d'un clic ont des cartes compactes.
- Labo est rangé en bas de Pipeline. Le bouton Checklists quitte l'en-tête pour la fenêtre Santé et
  la catégorie Pipeline.
- Model Check et Santé partagent les mêmes cartes et le même verdict (`ui/widgets.py`).
- **Marges harmonisées** (échelle 4 / 8 / 12 / 14 px) : fenêtres d'outils, cartes, barre, aide.
- **Icônes plus parlantes** :
  - History : horloge barrée (« supprimer ») ;
  - Pivot centre / Pivot bas : un cube et son pivot ;
  - Maya ▾ : des fenêtres ; Vue ▾ : un viewport ;
  - Dossier de la scène : en tuile, comme les autres outils (elle était écrasée par l'icône plate
    d'une action).
- Les descriptions des cartes compactes se terminent par « … » quand la place manque.

## [0.14.0] - 2026-12-07

### Ajouté
- **Model Check, sanity check complet** : 11 contrôles de scène en plus, soit 39 en tout. Ils
  couvrent les nodes inconnus, les contraintes, l'animation, les expressions, les shapes multiples
  ou orphelines, les objets cachés, les normales verrouillées, les lumières, les caméras et les
  render layers. Le profil « Sanity check complet » est utilisé par défaut.
- **Corriger le sûr** : répare en un seul Ctrl+Z tout ce qui ne change rien de visible.
- **Combiner** (action rapide, menu ⋯, et étape d'enchaînement) :
  - le résultat est un seul mesh, nommé comme le premier sélectionné et rangé à sa place ;
  - il ne laisse aucun groupe ni transform vide ;
  - l'historique est supprimé et le pivot recentré.
- **Documentation dans Maya** : un lecteur intégré, hors ligne, avec recherche dans la page.
- `docs/ROADMAP_UX.md` : la feuille de route « moins de boutons, savoir où regarder ».

### Modifié
- **Model Check redessiné** :
  - un verdict coloré et trois compteurs ;
  - une carte par problème, triée par gravité, avec [Voir] et [Corriger] ou [→ outil] ;
  - ce qui est OK est masqué, et les réglages sont dans « ⋯ ».

### Retiré
- L'ouverture de la documentation dans le navigateur : il n'y a pas d'internet au studio. La
  toolbox n'ouvre plus jamais de navigateur, et `check.py` le vérifie.

## [0.13.3] - 2026-12-02

### Modifié
- **Pluie, repère Objet : la pluie suit l'orientation de chaque bâtiment.** Les étirements X et Y
  (taches, flaques, calques bruit) tournent avec le bâtiment autour de la verticale. Deux
  bâtiments identiques tournés à 90° ont maintenant le même rendu : avant, une flaque étirée
  suivait le faîtage d'un toit et traversait l'autre.
  - Le haut reste le ciel et la taille reste celle du monde (inchangé depuis la 0.13.2).
  - Asset couché (Z-up) : l'outil prend son axe horizontal.
  - Après avoir tourné un bâtiment : [Coulures : recalculer]. C'est automatique à chaque Mouiller,
    aperçu ou changement de repère.

## [0.13.2] - 2026-12-02

### Modifié
- **Pluie, repère Objet** : chaque objet garde son propre motif, mais la **taille** et le **sens**
  sont ceux du monde.
  - Agrandir un objet n'agrandit plus les taches ni les coulures.
  - Le tourner ne fait plus couler la pluie de côté : elle va toujours de haut en bas.
  - Technique : position du monde moins une « ancre » de l'asset (bas-centre de sa boîte), posée
    sur chaque shape. Avant, l'outil utilisait les coordonnées propres à l'objet, qui suivaient
    son échelle et sa rotation.
  - Après avoir **déplacé** un objet en mode Objet : [Coulures : recalculer]. C'est automatique à
    chaque Mouiller, aperçu ou changement de repère.

## [0.13.1] - 2026-12-02

### Corrigé
- **Pluie : fatal error en ajoutant un calque texture pendant l'IPR.** Ajouter un calque
  supprimait TOUS les noeuds des calques puis les recréait **sous les mêmes noms** dans la foulée
  (5 noeuds pour un bruit + une texture). MtoA retrouve ses noeuds par leur nom : fatal error.
  Désormais chaque calque a sa propre identité et ses noeuds `JTB_Wet_L<id>_*` :
  - **ajouter** un calque crée seulement SES noeuds, sans rien supprimer ;
  - **réordonner, activer ou désactiver** rebranche la pile, sans rien créer ni supprimer ;
  - **retirer un calque ou changer son mode** supprime ses anciens noeuds après les avoir
    débranchés. Les nouveaux portent un nom neuf, jamais celui d'un noeud supprimé.
- **Pluie : les textures ne sont plus rechargées à chaque mouvement de slider.** Un attribut n'est
  écrit que si sa valeur change. Avant, le chemin de chaque texture était réécrit à chaque
  réglage, même pour un autre calque.

### Modifié
- Les scènes mouillées avant cette version : au premier réglage de calque, les anciens noeuds
  `JTB_Wet_L00_*` sont remplacés une seule fois par le nouveau nommage.

## [0.13.0] - 2026-12-02

### Ajouté
- **Pluie : repère au choix**, en haut de la fenêtre : **Monde** (la pluie tombe du ciel, même sur
  un objet tourné ou importé en Z-up ; conseillé pour le set dress) ou **Objet** (la pluie reste
  collée à l'objet qui bouge ; le haut est son axe Y). Le choix est enregistré dans la scène et dans
  les presets.
- **Pluie : calque Occlusion (AO)** (aiAmbientOcclusion), deux entrées dans [+ Calque] :
  - **creux mouillés** : l'eau stagne dans les recoins (Ajouter, inversé) ;
  - **abri au sec** : pas de pluie sous les balcons et les corniches (Multiplier).
  Réglages : **Distance** (conseillé 50) et **Étalement** (conseillé 0.8), plus le Falloff
  habituel. Échantillons dans « Avancé ». Tous se règlent sur place, sans reconstruire.

### Corrigé
- **Pluie « de gauche à droite ET de haut en bas »** sur les objets tournés : le fondu des
  coulures était calculé dans le repère de l'objet, mais les stries et les taches dans celui du
  monde. Les deux axes se croisaient. Tout suit maintenant le même repère.

### Modifié
- Par défaut, la pluie est désormais en repère **Monde**. Avant, le résultat était un mélange des
  deux repères. Pour l'ancien comportement « collé à l'objet », choisis **Objet**.

## [0.12.3] - 2026-12-02

### Corrigé
- **Pluie : l'aperçu « Final » du masque était devenu terne** depuis la 0.12.1. Les valeurs par
  défaut des calques avaient été affaiblies : opacité 0.6 au lieu de 1, bruit resserré, calque
  Hauteur inversé à 10-50. Elles reviennent à celles de la 0.11.1 (opacité 1, bruit 0-1, pente
  0.4-0.9, hauteur 0-100 non inversée). Valeurs conseillées alignées. Test de non-régression.

## [0.12.2] - 2026-12-02

### Corrigé
- **Pluie : « Voir le masque au rendu » plus robuste.**
  - Trouve aussi les shading groups de la **sélection**, et ceux où le shader mouillé passe par un
    mix ou par `aiSurfaceShader`.
  - Bascule aussi `aiSurfaceShader`, qu'Arnold lit en priorité : avant, l'aperçu n'y changeait rien.
  - Retour aux shaders : remet exactement les branchements d'origine des deux entrées.
  - Si rien ne peut être montré, l'outil le dit en rouge au lieu d'afficher « 0 shading group ».
    Le Script Editor liste les SG basculés et l'étape affichée.

## [0.12.1] - 2026-12-02

### Corrigé
- **Pluie : fatal errors** pendant l'IPR Arnold. Chaque réglage d'un calque reconstruisait (supprimait
  puis recréait) les noeuds pendant que le rendu les lisait. Désormais les réglages (échelle,
  opacité, seuils, taille du bruit) sont mis à jour **sur place** ; la reconstruction n'a lieu que si
  l'on ajoute / retire / réordonne un calque ou change son mode, et elle débranche le masque AVANT
  de supprimer les anciens noeuds.
- **Pluie : la sélection n'est plus perdue** (création de noeuds = Maya sélectionnait le nouveau
  noeud) : mouiller, calques et aperçu du masque gardent ta sélection.

### Modifié
- **Pluie allégée** : 2 à 3 réglages visibles par bloc (Intensité ; Taches : couverture, bord,
  taille ; Flaques : couverture, bord, étirement ; Coulures : force, longueur, largeur ; Matériau),
  chacun avec un bouton **valeur conseillée** à côté (un clic l'applique). Le reste passe dans
  « Réglages avancés ». Calques : Nom, Mode, Opacité, échelle / taille / seuil, Falloff ; le reste
  derrière « Avancé ». Panneau du calque défilant (plus de champs écrasés).
- Valeurs par défaut des calques plus sages (opacité 0.6, bruit taille 0.5, seuils centrés).

## [0.12.0] - 2026-12-02

### Ajouté
- **Quick Sets** : sélections mémorisées (objets, groupes ou faces / arêtes / sommets), rappelées en
  un clic. **Barre « SETS »** toujours visible dans la toolbox : [+] crée un set depuis la sélection
  (nom deviné, couleur auto), pastilles colorées avec le nombre d'éléments, clic = sélectionner,
  Shift = ajouter, Ctrl = retirer, double-clic = renommer, clic droit = ajouter / retirer la
  sélection, couleur, isoler, cacher / montrer, supprimer le set (jamais son contenu). Retour
  visuel immédiat (✔ dans la barre). Fenêtre Quick Sets (grandes pastilles, filtre). Action
  rapide « Nouveau set » ; `jerem_toolbox.run_set(1)` pour des raccourcis clavier.
- `ui/widgets.FlowLayout` (pastilles qui passent à la ligne) et `rgba()`.

## [0.11.1] - 2026-12-02

### Ajouté
- **Contour (falloff) du blanc**, réglable partout dans la pluie :
  - Flaques : leur propre **Couverture** et **Bord (falloff)**, séparés des taches des murs ;
  - Taches : « Douceur » renommée **Bord (falloff)** ;
  - chaque calque : **Seuil du contour** (où passe le bord), **Falloff** (largeur du dégradé, en
    unités pour le calque Hauteur), **Forme du contour** (le blanc s'éteint vite ou tient longtemps).

## [0.11.0] - 2026-12-02

### Ajouté
- **Barre du haut : « Origine »** : pivot en bas au centre ET asset posé au centre du monde (0, 0, 0).
- **Pluie en CALQUES illimités** (Wetness > onglet Calques) : textures perso (triplanaire ou UV, canal,
  échelle), bruit, pente, hauteur ; modes Ajouter / Soustraire / Multiplier / Écran ; opacité,
  seuils, inversion ; ordre, dupliquer, désactiver ; enregistrés dans la scène et dans les presets.
  Preset « Pied de mur mouillé (calques) ».
- **Étirement X / Y** : des flaques (leur propre bruit, sans déformer les murs), des taches, et de
  chaque calque bruit / texture.
- **Maps packées ORM / ARM / AORM** (R = occlusion, V = roughness, B = metallic), RMA, MRA, glTF
  MetallicRoughness : une définition (`core/texmaps.py`) utilisée par Texture Builder, Ingest, Smart
  Assign UDIM et Assign+.
- Recherche : Ctrl+F, Entrée = ouvre le premier résultat, texte d'aide plus clair.

### Modifié
- Barre du haut aérée (Copier / Coller ⇄ passent dans Plus) ; barres MAYA / VUE plus espacées ;
  fenêtre principale un peu plus large.
- Calques texture en triplanaire : échelle 1 = une image tous les 100 unités (était 1 unité).

### Corrigé
- **Titre de la fenêtre figé sur « 0.4.0 »** : Maya gardait l'état (et le titre) de l'ancien
  panneau ; l'état est oublié et le titre forcé à la version chargée.
- Raccourci clavier compatible PySide6 (QShortcut). Création des file nodes de la pluie (asTexture).

## [0.10.1] - 2026-11-30

### Corrigé
- **Assign+ échouait sur « cannot make assignment to 'HDRI2_SG' shader »** (retour de test de
  Jérémie, 3 meshes, 0 assigné). Deux erreurs : la réparation ne visait que le MESH alors que le
  fautif était le SHADING GROUP (plus rattaché au renderPartition) ; et Maya n'émet qu'un warning,
  sans erreur, donc l'échec n'était pas détecté.
  `force_assign` monte maintenant en escalade, en VÉRIFIANT l'appartenance au SG après chaque essai :
  1. assignation normale ; 2. réparation du mesh ; 3. réparation du SG (verrou, renderPartition) ;
  4. contournement : nouveau SG propre sur le même shader (surface, displacement, volume, AOV) ;
  5. dernier recours (option, activée) : reconstruction du mesh (copie propre, même nom / position).

### Ajouté
- Scene Doctor : **Shading groups hors renderPartition** (réparation sûre, incluse dans « Tout réparer »).
- Crash Test : `HDRI_Orphan_SHSG` + `Orphan_Target` pour reproduire ce cas.
- `dev/check.py` : simulation de Maya (warning sans erreur) pour 4 cas : normal, SG hors
  renderPartition, SG référencé cassé, mesh emmêlé. Vérifié : l'ancien moteur échoue ces tests.

## [0.10.0] - 2026-11-30

### Ajouté
- **Assign+** (Shading) et action rapide **Plus > Assign+** : la sélection (shader, shading group ou
  textures dans l'Hypershade + objets, groupes ou faces dans le viewport) est assignée QUOI QU'IL
  ARRIVE. Si Maya refuse (« Connection not made ») : déverrouillage, coupure des connexions de
  shading fantômes / emmêlées (instObjGroups), passage par lambert1, puis la cible. Textures seules
  -> aiStandardSurface créé (nom deviné, nomenclature) et branché avec les bons colorspaces ;
  shader + textures -> textures branchées sur ce shader (nectar de Connect_textures). Refuse
  proprement un SG de dôme / de light et un objet référencé. Remettre sur lambert1, Démêler.
- `core/shading.py` : moteur d'assignation robuste partagé.
- Scene Doctor : contrôle **Assignations emmêlées** (réparation : garde le par-face).
- Crash Test : `Tangled_Box`, un mesh volontairement emmêlé pour reproduire le bug.

### Modifié
- Smart Assign (par nom et UDIM) et Shader Library assignent avec le moteur robuste (réparent au besoin).
- Scene Doctor « Objets sans shader » renvoie vers Assign+.

## [0.9.0] - 2026-11-30

### Ajouté
- **Catégorie Labo 🧪** et outil **Labo** : tes scripts `.py` / `.mel` à l'essai, listés avec leur
  description (docstring ou commentaires de tête), [LANCER] dans un bloc d'undo (un Ctrl+Z),
  erreurs affichées sans casser Maya, [Ajouter à l'étagère] (bouton 🧪), [Éditer], [+ Nouveau
  script] (modèle), glisser-déposer de fichiers sur la fenêtre, filtre.
- Paramètres > Dossiers : « Dossier Labo » (perso ou partagé). `jerem_toolbox.run_labo("script.py")`.
- `labo/exemple_labo.py` : le seul script du Labo versionné (dépôt public) ; `check.py` le vérifie.

## [0.8.3] - 2026-11-30

### Corrigé
- **Copier la nouvelle version PAR-DESSUS l'ancienne (même dossier) gardait la 0.4** : l'installeur
  ne vidait la mémoire que si le dossier changeait. Il oublie maintenant TOUJOURS la version en
  mémoire ; les boutons d'étagère comparent la version sur le disque à celle en mémoire et
  rechargent si elles diffèrent.
- L'ancien `INSTALL_DRAG_DROP.py` restait dans le dossier après la copie (la copie n'efface pas) :
  l'installeur supprime les installeurs d'anciennes versions de son dossier.

### Ajouté
- `dev/check.py` : scénario « copie par-dessus dans le même dossier » (installeur, étagère,
  carte) + suppression de l'ancien installeur.

## [0.8.2] - 2026-11-30

### Corrigé
- **La réinstallation montrait toujours la 0.4 (la 0.8.1 ne corrigeait pas ce cas)** : Maya importe
  le fichier glissé SOUS SON NOM ; l'installeur 0.4, déjà importé sous `INSTALL_DRAG_DROP`,
  était réutilisé (et son dossier était en tête du sys.path) : c'est l'ANCIEN installeur qui
  tournait, le nouveau code n'était jamais exécuté.
  L'installeur s'appelle maintenant **`INSTALL_JeremToolbox_<version>.py`** (nom unique par
  version) ; il retire du sys.path les autres dossiers de toolbox et oublie les anciens
  installeurs en mémoire. Les boutons d'étagère font de même.

### Ajouté
- `dev/check.py` : un seul installeur, nommé d'après VERSION ; simulation du glisser-déposer de
  Maya avec un ancien installeur en mémoire (le nouveau doit s'exécuter).
- `docs/INSTALL.md` > Dépannage : procédure de secours à coller dans le Script Editor.

## [0.8.1] - 2026-11-30

### Corrigé
- **Réinstaller affichait l'ancienne version (ex : 0.4 au lieu de 0.8)** : Maya gardait en mémoire
  la toolbox déjà chargée depuis un autre dossier. L'installeur, les 2 boutons d'étagère et les
  boutons ajoutés depuis les cartes font maintenant passer LEUR dossier en premier et oublient une
  version chargée depuis ailleurs (fenêtres de l'ancienne version fermées).

### Ajouté
- Test de non-régression dans `dev/check.py` : rejoue « 0.4 en mémoire puis installation de la
  nouvelle » pour l'installeur, l'étagère et les cartes ; aucun commit possible si ça revient.
- Alerte au lancement si plusieurs dossiers de toolbox sont présents dans Maya (lequel est chargé,
  lesquels sont en trop).
- Survol du numéro de version (en-tête) = dossier d'où la toolbox est chargée ; idem dans le
  Script Editor à chaque ouverture.

## [0.8.0] - 2026-11-30

Rien de cette version n'a encore tourné dans Maya : tout est 🧪 (docs/TESTS.md, section 11).

### Ajouté
- **Paramètres** (⚙ dans l'en-tête, outil Pipeline) : page construite depuis un registre unique
  (`core/settings.py`), sections Nomenclature, Shaders & textures, Hiérarchie, Sécurité, Dossiers,
  Export & versions, Interface, Sauvegarde. Chaque réglage dit quels outils l'utilisent ;
  enregistrement immédiat.
- **Nomenclature** (`core/nomenclature.py`) : suffixes par type au choix (défaut : `_grp`, `_mesh`,
  `_lgt`, `_cam`, `_loc`, `_crv`, `_jnt`, `_SI`, `_SH`, `_SG`), variantes reconnues (`_MAT`, `_GEO`,
  `SG` collé...), 9 règles (suffixe, variante, unique, numéros, noms par défaut, caractères,
  SG = shader, shape, PascalCase), préréglages, exemples en direct, import / export JSON.
  Choisir `_MAT` à la place de `_SH` fait de `_SH` une variante : la passe la renomme.
- **Passe de nettoyage des noms** : liste cochable avant / après / pourquoi, nom corrigeable à la
  main, un Ctrl+Z ; depuis Paramètres, l'étape d'enchaînement « Nomenclature : appliquer »
  (ajoutée à Nettoyer un import, Publier un asset, Livraison modeling), le Renamer et le Scene Doctor.
- Scene Doctor : contrôles **Nomenclature** (aperçu exact + réparation) et **Hiérarchie**
  (groupes manquants, racines hors preset, meshes à la racine).
- Scene Setup : « Vérifier la scène », « En faire la référence ».
- Model Check : contrôle « Nomenclature » (28 contrôles).
- Renamer : « Shaders et SG » + « 5. Ma nomenclature » + bouton Paramètres.

### Modifié
- **Tous les outils qui créent des shaders, SG, groupes, StandIns suivent la nomenclature** (plus
  de `_MAT` / `SG` codés en dur) : Texture Builder, Material Unifier, Ingest, Smart Assign UDIM,
  Shader Library, StandIn Tools, Grouper, Roughness Gamma.
- Réglages branchés : colorspace des maps couleur (sRGB / ACEScg), format .ma / .mb, chiffres de
  version, StandIns compressés, emplacement des snapshots, snapshot des nouveaux enchaînements,
  confirmation « toute la scène », messages viewport, GIF d'aide.
- Éditeur des suffixes de textures partagé (Texture Manager et Paramètres).
- Charte : « un gros bouton par vue » vérifié par fonction ; fond correct des zones défilantes.

## [0.7.0] - 2026-11-30

Rien de cette version n'a encore tourné dans Maya : tout est 🧪 (docs/TESTS.md, section 10).

### Ajouté
- **Path Mapper** (Pipeline) : table de règles De -> Vers appliquée à toute la scène (textures,
  textures Arnold, StandIns, volumes, caches Alembic / GPU, image planes, IES, références),
  aperçu avant / après / trouvé, « ✨ Deviner depuis un dossier », seulement si le nouveau
  fichier existe (défaut), UDIM et séquences, JSON, un Ctrl+Z. Nectar de jj_convertFilePath.
- **StandIn Tools** (Pipeline) : export .ass par objet / par enfant / un fichier, recentré,
  .ass.gz, séquences, remplacement par des StandIns ; état des StandIns de la scène avec la
  dernière version sur le disque, mise à jour en un clic, nouvelle version d'une source ; mode
  d'affichage ; boucles avec décalage aléatoire. Réunit ASS_increment, nb_assExporter, nb_ass_loop.
- Étapes d'enchaînement « Path Mapper » et « StandIns : dernière version ».
- Micro-gains : Plus > Sélectionner (même matériau, même taille, tout le caché, copies) ;
  Plus > Rendre la sélection (région) ; Scene Doctor -> bouton vers l'outil qui règle chaque
  problème + bouton Model Check ; checklist : clic droit > lancer un enchaînement (et cocher) ;
  carte d'outil : clic droit > ajouter comme étape ; Grid Fill au clavier ; dossiers récents ▾.
- **Charte de design** `docs/DESIGN.md`, vérifiée par `dev/check.py` (TOOL_ID, un gros bouton
  par vue, MAJUSCULES, kinds, libellés anglais, styles de label).
- Habillage des 13 outils en fenêtres Maya cmds (`ui/cmds_skin.py`) : même en-tête, mêmes
  couleurs, titre unifié.
- GIF illustratifs : Path Mapper, StandIn Tools.

### Modifié
- Cohérence : gros bouton principal partout (Scene Doctor TOUT RÉPARER (SÛR), Renamer RENOMMER,
  Scene Setup, Wetness, Anti-tiling, Shader Library IMPORTER, Ingest IMPORTER PROPRE) ;
  libellés en français (UV : Redresser les UV, Ranger, Aligner, Tourner ; Remplacer ; Remettre
  les shaders d'avant ; Exposition) ; titres de section uniformes ; style des boutons ▾.
- Texture Manager : bouton vers Path Mapper. Message d'erreur du lanceur accentué.
- `core/qt` : `maya_ui_pointer`, `wrap`.

## [0.6.0] - 2026-11-30

Rien de cette version n'a encore tourné dans Maya : tout est 🧪 (scénarios : docs/TESTS.md).

### Ajouté
- **Model Check** (Modeling & UV) : 27 contrôles qualité (noms, général, topologie, UV)
  jusqu'à la face / l'arête / le sommet fautif. Profils fournis (Asset set dress, Livraison
  modeling strict, Temps réel / jeu, Essentiel) + profils perso en JSON. Clic = sélection ;
  [Réparer] (historique, freeze, pivot, shapes, doublons, groupes vides, arêtes nulles) ou
  lien vers l'outil qui règle (NGon Fixer, Grid Fill, Smart Assign, UV Straighten, Renamer).
  Rapport JSON. Liste de contrôles d'après modelChecker (Jakob Kousholt, MIT).
- **Enchaînements** (Pipeline) : enchaîner des outils en un clic. 24 étapes (sélection,
  nettoyage, modeling, shading, set dress, contrôle, pipeline, vue), barrières (Model Check,
  « Bloquer si... »), pause, snapshot automatique, un seul Ctrl+Z, journal par étape.
  6 enchaînements fournis, les tiens en JSON (import / export), bouton d'étagère,
  `jerem_toolbox.run_chain("nom")`.
- Shader Library : **⇄ Remplacer le shader de la sélection** (assignations par face gardées).
- UV Straighten : damier posé à l'ouverture / retiré à la fermeture (options), motif et
  répétition retenus.
- Smart Assign UDIM : **glisser-déposer** du dossier (ou d'une texture) sur la fenêtre.
- Ingest : **choix du modèle** quand la source en contient plusieurs (ou tous) ; **PAR LOT** :
  un dossier = N assets rangés côte à côte, un seul Ctrl+Z.
- Transform Tools : « Même géométrie (UV libres) ».
- `docs/THIRD_PARTY.md` ; liste finale de l'entonnoir (`docs/INVENTAIRE.md` § 4).
- GIF illustratifs : Model Check, Enchaînements.

### Modifié
- **Empreinte d'instance avec hash des UV** : « Meshes identiques » et « Copies -> instances »
  ne confondent plus une copie re-dépliée avec le master.
- Ingest : bouton principal INGEST en grand ; dossier d'export sur une ligne.
- Messages viewport coupés pendant un enchaînement (`maya_utils.quiet()`), Script Editor complet.
- `core/shortcuts.add_command_to_shelf` : bouton d'étagère pour n'importe quelle commande.
- Recettes : tableau recette -> enchaînement fourni.

## [0.5.0] - 2026-11-30

Rien de cette version n'a encore tourné dans Maya : tout est 🧪 (scénarios : docs/TESTS.md).

### Ajouté
- Catégorie **Modeling & UV** et 2e bouton d'étagère « JTB Modeling » (la toolbox ouverte
  directement sur cette catégorie ; `jerem_toolbox.show(category="modeling")`).
- **UV Straighten** : STRAIGHT UVs horizontal / vertical (grand côté de chaque île détecté),
  Rectify Selected, Rotate 90 / 180, Arrange (Unfold3D, sinon layout natif), Sort, damier UV
  (8 motifs générés + texture perso + répétition, shaders d'origine remis à l'identique),
  transfert d'UV vers plusieurs cibles. Code original.
- **NGon Fixer** : trouver / convertir les faces de 5 côtés et plus, compteurs, centre posé sur
  la courbure, motif tournable, formes creuses triangulées puis regroupées. Un seul Ctrl+Z.
- **Grid Fill** : boucher un trou en quads (Auto / Quad / Triangle), Segments, Offset, Relax,
  rotation, aperçu en direct, Valider = fusion des sommets du bord.
- **Smart Assign**, onglet « Par tuile UDIM » : un aiStandardSurface par tuile, assigné aux
  faces de la tuile, colorspaces lus dans l'OCIO, normal via aiNormalMap, Reset.
- **Crash Test** : scène neuve pleine de problèmes volontaires + `docs/TESTS.md` (scénarios
  rapides) + checklist « Test de la toolbox ».
- Scene Doctor : contrôle « N-gons ».
- **Réglages en JSON** : Plus > Exporter / Importer mes réglages ; presets Wetness (Bruine,
  Averse, Après la pluie + les tiens, dans un JSON partageable).
- Texture Manager : **table de suffixes éditable** (`_D`, `_N`, `_R`...), utilisée partout où
  le rôle d'une texture est deviné.
- Shader Library : **vignette par rendu Arnold** d'une sphère (repli : capture viewport).
- Ingest : **tableau matériau <-> textures modifiable** avant conversion ; **export .ma +
  vignette** automatique.
- Barre d'actions : **Copier ⇄ / Coller ⇄** (Maya Clipboard en un clic). Barre VUE :
  **mode Présentation** (grille, HUD, manipulateurs cachés puis remis à l'identique).
- Icônes : NGon Fixer, Grid Fill, Crash Test, Modeling, étagère Modeling, réglages, UV,
  copier / coller, présentation. GIF : UV Straighten, NGon Fixer, Grid Fill.

### Modifié
- **Assign by Mesh Name devient Smart Assign** (même outil, même onglet d'origine, + UDIM).
- UV Straighten passe de Shading à Modeling & UV (`tools/modeling/`).
- Widgets communs : `big_button` (un seul bouton principal par fenêtre) et `stat_box`.
- `check.py` : tests purs topologie, tuiles UDIM, types de maps, réglages JSON ; captures UI
  de la catégorie Modeling et des onglets.

## [0.4.0] - 2026-11-30

### Ajouté
- **Shader Library** (Shading) : bibliothèque de shaders rangée par catégorie
  (`shader_library/<Catégorie>/<Nom>.ma + .json + .png`). Enregistrer la sélection (nom,
  catégorie, description, tags, vignette du viewport), rechercher, importer, importer et
  assigner. Dossier par défaut dans le dépôt, modifiable (partage studio).
- **5 shaders** dans la bibliothèque : `Glass_FacadeJitter`, `Glass_ShopWindowSticker`,
  `Glass_WindowPaneTilt`, `Metal_PackedMask`, `Rock_MountainLayered` (vignettes illustratives).
- **Nettoyeur de .ma** (`core/ma_sanitize.py`) : ne garde que les noeuds et leurs
  connexions.
- Recette « Lookdev rapide avec la bibliothèque de shaders ».

### Garde-fous
- Un .ma importé (bibliothèque **et** Ingest) ne peut plus écraser l'OCIO, la résolution,
  les render settings ni les AOV de la scène, ni réclamer des plugins d'autres studios.
- Colorspaces d'un shader importé adaptés à la config OCIO de la scène (`srgb_texture`
  ACES -> `sRGB` en config Maya, et inversement).
- Bibliothèque dans le dépôt public : chemins de textures réduits au nom de fichier ; les
  dossiers d'origine sont mémorisés en local seulement pour retrouver les textures.
- `dev/check.py` : scanne aussi les `.ma` (aucun chemin studio) et teste le nettoyeur.

## [0.3.0] - 2026-11-30

Itération « gagner du temps partout » + Ingest + garde-fous. Risques et préventions dans
`docs/AMELIORATIONS.md`.

### Ajouté
- **Ingest** (Pipeline) : importe n'importe quel asset (FBX, OBJ, ABC, USD, MA/MB, zip
  Sketchfab, dossier), puis échelle auto (source en mètres détectée), nettoyage (caméras /
  lights, historique, noms, UV sets vides, groupes vides), rangement sous `<Asset>_grp` à
  l'origine, textures retrouvées, matériaux convertis en aiStandardSurface (colorspaces,
  packs glTF metallicRoughness / ORM), rapport. Glisser-déposer du fichier dans la fenêtre.
- **Anti-tiling & OSL** (Shading) : rotation / décalage d'UV aléatoires par objet en noeuds
  natifs (aiUvTransform + user data), réversible ; bibliothèque de shaders OSL.
- **Barre MAYA** : Hypershade, Outliner, Attributs, Render Settings, Layers (Render Setup),
  Arnold RV, Références, UV Editor, Node Editor, Script Editor + menu Plus (Light Editor,
  Namespace, Plug-ins, Color Management, Préférences, Hotkeys).
- **Barre VUE** : Textures, Wire, X-Ray, Gris, Géo seule, Lumières, Polys, Cadrer (toutes les vues).
- Actions rapides : **Snapshot** (copie de secours datée sans changer de fichier),
  **Grouper** (nom + pivot en bas automatiques), Copier les noms, Copier le chemin de la
  scène, Dossier des snapshots (menu Plus).
- **Clic droit sur un outil** : ajouter à l'étagère, assigner un raccourci clavier (jeu de
  raccourcis dédié, celui de Maya n'est jamais modifié), copier la commande Python.
- Scene Doctor : **Meshes sans UV**, **UV sets vides** (réparable), **Textures sans .tx** ;
  **aperçu exact des nouveaux noms** pour « Noms en double ».
- Wetness : coulures en **espace objet** (suivent les objets déplacés), recalcul automatique,
  **relief aplati dans les flaques**.
- **docs/RECETTES.md** : 7 workflows complets (asset externe, kit FBX, scène reçue, set
  dress, pluie, avant rendu, livraison).

### Garde-fous
- Avant chaque outil « SAUVEGARDE AVANT » : proposition de **Snapshot** (demander / toujours
  / jamais, réglable dans le menu Plus).
- Ingest : namespace temporaire (la scène existante n'est jamais touchée), un seul Ctrl+Z,
  **extraction zip protégée** (aucun fichier écrit hors du dossier, testé).
- Au lancement : avertissement si Maya < 2022, Python < 3.7, ou Arnold non chargé.
- `dev/check.py` construit maintenant **toutes les fenêtres Qt** hors Maya et teste Ingest,
  le zip piégé et les raccourcis clavier.

### Corrigé
- **Compatibilité Maya 2025 (PySide6)** : `QActionGroup` et `exec_` passaient par des
  chemins Qt5 uniquement ; la fenêtre aurait planté sous 2025 (trouvé par le nouveau test UI).
- **Thumb Cam** (bug d'origine) : le correctif v1.5 appelait `_lighting_grp` qui n'existait
  pas ; le choix d'éclairage `__LIGHTING__` / rig THUMB était ignoré à l'écriture de l'image.

## [0.2.0] - 2026-11-30

Itération « risques prioritaires + P1 ». Détail des risques et de leur prévention dans
`docs/AMELIORATIONS.md`.

### Ajouté
- **Assign by Mesh Name** (Shading) : assigne chaque shader au mesh du même nom
  (`Facade_MAT` -> `Facade_MESH`), avec un tableau d'aperçu avant d'appliquer. Couvre le
  workflow Substance « un mesh = un jeu de textures » des anciens builders.
- **Aperçus animés (GIF)** : l'aide **?** et le panneau du bas jouent une animation de
  l'outil. 7 GIF livrés (Scene Doctor, Renamer, Transform Tools, Wetness, Texture Manager,
  Light Scatter, Assign by Mesh Name), générés par `dev/gen_previews.py`. Les captures
  perso dans `Documents/maya/jerem_toolbox/previews/<id>.gif` sont prioritaires.
- **Récents** : section de la fenêtre avec les 6 derniers outils ouverts.
- **Wetness** : choix de l'échelle de la scène (cm, m, dm, mm).

### Corrigé
- 🔴 **Scene Doctor > Shaders inutilisés** : ne passe plus par « Delete Unused Nodes ». Seuls
  les noeuds listés et les textures / utilitaires qui ne servent QU'À eux sont supprimés.
- 🟠 **Copies -> instances** : une copie dont la géométrie, les shaders (y compris par face)
  ou la hiérarchie diffèrent du master est ignorée au lieu d'être écrasée, avec la raison.
- 🟠 **Wetness** : sommets des coulures convertis dans l'unité vue par Arnold (cm), quelle
  que soit l'unité de travail. Les bruits suivent l'échelle de la scène.
- **Recharger** ferme d'abord les fenêtres d'outils ouvertes (évite des boutons qui
  pointent vers l'ancien code).

## [0.1.0] - 2026-11-30

Première version publiée (numérotée 1.0.0 dans le tout premier commit, renumérotée 0.1.0 :
la toolbox n'a pas encore tourné en production).

Refonte complète : l'ancienne MyToolbox v0.8.5 et les scripts de `hello*.txt` sont réunis
dans une seule toolbox Maya. Le détail des décisions est dans `docs/INVENTAIRE.md`.

### Ajouté
- **Fenêtre principale** dockable (PySide2/6) : catégories, recherche, favoris, barre
  d'actions rapides, panneau « Quand l'utiliser », pastilles de risque.
- **Registre unique** des outils (`registry.py`) qui alimente l'UI, la doc HTML et `docs/TOOLS.md`.
- **Scene Doctor** : 20 contrôles (virus script nodes, noeuds inconnus, Turtle, shaders
  inutilisés, namespaces / layers vides, pasted__, shapes, doublons, historique, objets
  sans shader, scale négatif, cachés, textures manquantes, colorspaces suspects,
  références déchargées), réparation ciblée ou « Tout réparer (sûr) ».
- **Renamer** avec aperçu : nettoyage FBX / pasted / namespace, numérotation, remplacer
  (texte ou regex), affixes, suffixe selon le type.
- **Texture & Colorspace Manager** : tableau des file nodes, colorspace AUTO (sRGB /
  ACEScg / Rec709 / linéaire pour la couleur, Raw pour les données), forcer, UDIM, filtre,
  repath, retrouver les fichiers manquants.
- **Transform Tools** : pivots, freeze / reset / lock, poser au sol, poser sur une surface
  (raycast), match transform, random T/R/S avec seed, offset cumulatif, copies ->
  instances, sélection par nom / shader / meshes identiques.
- **Checklists** : modèles (Réception de scène, Livraison set dress, Avant rendu, Publish
  asset), points auto-vérifiés via le Scene Doctor, sauvegarde dans la scène ou en perso.
- **Wetness (pluie & coulures)** : couche mouillée automatique et réversible sur les
  aiStandardSurface (couleur, roughness, coat). Masque 100 % noeuds natifs : taches façon
  marbre (aiNoise + distorsion), flaques au sol, coulures depuis le haut de chaque objet
  (bruit étiré ou texture de coulures en aiTriplanar), aperçu du masque dans l'IPR.
- `dev/preview_wetness.py` : aperçu du masque hors Maya (docs/img/wetness_masks.png).
- **Light Tools** : exposure en stops, intensité, light groups AOV, area lights -> planes.
- **Scene Setup** : presets JSON (Shot VFX, Set Dress, ToDelete) et presets perso.
- Actions rapides : History, Freeze, Pivot centre, Pivot bas, Noms propres, Isoler, Save +1, Dossier.
- Installeur glisser-déposer (`INSTALL_DRAG_DROP.py`) avec étagère et icône.
- 41 icônes (SVG + PNG) générées par `dev/gen_icons.py`.
- Documentation : README, TOOLS (généré), INSTALL, CONVENTIONS, INVENTAIRE, OSL, JOURNAL.
- `dev/check.py` : contrôles hors Maya (registre, imports, fonctions pures).

### Corrigé (avant publication)
- Recherche de la toolbox insensible aux accents.
- Renamer : une regex invalide est signalée au lieu d'être ignorée en silence.
- Poser sur la surface : au plus 1 500 rayons, lancés depuis le bas de l'objet (évite de
  figer Maya sur les meshes lourds).
- Installeur : chemin d'installation échappé (apostrophes, accents, espaces).

### Process
- `docs/AMELIORATIONS.md` : journal d'améliorations par itération et par domaine.
- `CLAUDE.md` : règles du dépôt (journaux à jour, check obligatoire avant commit).
- `dev/check.py` : refuse les chemins studio / e-mails, vérifie que la doc est à jour.

### Intégré (scripts existants, logique conservée)
- Arnold Texture Builder (ex KB3D Shader Builder 1.4), Material Unifier (ex BMS Shader
  Builder 1.4), TX Converter, Shader Split Preview, Roughness Gamma, SetDress Organizer
  (v2.3), Group per Asset, Asset Layout, Color Tags, Light Scatter, Export par Asset,
  Thumb Cam (1.4 + patchs 1.5), Maya Clipboard.

### Modifié
- Chemins studio supprimés (clipboard, fogcard, convert_paths...).
- Préfixes et racines KB3D désactivés par défaut (configurables en tête de module).
- Export par Asset : prend en compte la sélection (1 groupe = ses enfants).
- Thumb Cam : la proposition de groupe `__LIGHTING__` est faite au lancement, plus à l'import du module.

### Retiré
- Environ 55 anciens boutons : doublons, outils spécifiques, fonctions natives de Maya,
  outil tiers (Material Manager). Voir docs/INVENTAIRE.md.
- Dossiers Blender / Houdini / Substance : le dépôt se concentre sur Maya.
