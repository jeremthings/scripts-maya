# Jerem Toolbox - les outils (v0.36.2)

> Fichier généré par `dev/gen_docs.py` depuis `jerem_toolbox/registry.py`. Ne pas éditer à la main.

Chaque fiche répond à trois questions : **ce que ça fait**, **quand l'utiliser**, **comment**. Dans Maya, la même fiche s'affiche avec le bouton **?** de chaque outil.

| Pastille | Sens |
|---|---|
| 🟢 Sûr | ne détruit rien |
| 🟠 Modifie la scène | Ctrl+Z annule tout le clic |
| 🔴 Supprime / fusionne | fais un Save +1 avant |

## Sommaire

- **Scène & Clean** - Diagnostiquer et nettoyer une scène, renommer proprement.
  - [Santé](#health) - Est-ce que ma scène est propre ? Verdict en quelques secondes, Voir / Corriger sur chaque problème, puis Scene Doctor, Model Check ou Checklists pour aller plus loin.
  - [Scene Doctor](#scene-doctor) - Scanne la scène, liste les problèmes et les répare en un clic.
  - [Renamer](#renamer) - Renommer en lot avec aperçu : préfixe, suffixe, chercher/remplacer, numérotation, nettoyage des noms FBX.
  - [Quick Sets](#quick-sets) - Sélections mémorisées (objets ou faces) rappelées en un clic : barre SETS toujours visible.
  - [Scene Setup](#scene-setup) - Crée la hiérarchie de groupes standard (presets JSON éditables).
- **Set Dress** - Ranger, grouper, poser, disperser et aligner les assets.
  - [SetDress Organizer](#setdress-organizer) - Range un set automatiquement : groupes vides, historique, noms, hiérarchie, meshes isolés, tri. Onglet Lighting pour les lights.
  - [Group per Asset](#group-per-asset) - Met chaque mesh dans son propre groupe <nom>_grp, le tout sous une racine.
  - [Transform Tools](#transform-tools) - Pivots, freeze, lock, random T/R/S, offset, poser au sol / sur une surface, instances, sélection par nom ou par shader.
  - [Asset Layout](#asset-layout) - Aligne les assets en ligne pour les reviewer un par un, puis restaure.
  - [Color Tags](#color-tags) - Colore objets et groupes (viewport + outliner) pour s'y retrouver.
- **Shading** - Reconstruire les shaders Arnold, contrôler textures et colorspaces.
  - [Arnold Texture Builder](#texture-builder) - Construit un aiStandardSurface par jeu de textures d'un dossier, avec colorspaces justes et correcteurs exposés.
  - [Breakup Edges](#breakup-edges) - Usure d'arêtes procédurale (courbure + bruit + bump + arêtes arrondies) ajoutée à un shader, qu'il existe déjà ou non.
  - [Smart Assign](#assign-by-name) - Assigne les shaders tout seul : par nom de mesh (Facade_MAT -> Facade_MESH) ou un shader par tuile UDIM, avec les bons colorspaces.
  - [Assign+](#assign-plus) - LA porte pour mettre un shader : la sélection QUOI QU'IL ARRIVE (répare « Connection not made »), par nom / UDIM (Smart Assign), ou depuis ta Bibliothèque.
  - [Material Unifier](#material-unifier) - Nettoie les matériaux après un import FBX : noms canoniques, fusion des doublons (Wood1, Wood2... -> Wood), puis construction Arnold.
  - [Texture & Colorspace Manager](#texture-manager) - Tableau de tous les file nodes : chemin, fichier manquant, colorspace, UDIM, filtre. Correction en lot + repath.
  - [Roughness Gamma](#roughness-gamma) - Monte / baisse la roughness des shaders sélectionnés en un clic (gamma de l'aiColorCorrect).
  - [Shader Split Preview](#shader-preview) - Couleur aléatoire par shading group pour voir le découpage des matériaux, puis restauration exacte.
  - [Wetness (pluie & coulures)](#wetness) - Pluie automatique sur les shaders d'un asset : taches d'humidité façon marbre, flaques au sol, coulures depuis le haut des objets. 100 % noeuds natifs, réversible.
  - [Grunge (usure en 2 clics)](#grunge) - Rouille, saleté, poussière, mousse, coulures, arêtes usées : posées PAR-DESSUS les textures d'un asset en deux clics, réglables couche par couche, retirables.
  - [Shader Library](#shader-library) - Ta bibliothèque de shaders préférés : enregistrer, ranger par catégorie, importer (et assigner) en un clic, avec vignette et description.
  - [Anti-tiling & OSL](#anti-tiling) - Casse la répétition des textures : rotation / décalage d'UV aléatoires par objet, en noeuds natifs. + bibliothèque de shaders OSL.
  - [TX Converter](#tx-converter) - Convertit les textures d'un dossier en .tx Arnold (maketx), avec le bon colorspace et le nom attendu par Arnold.
- **Modeling & UV** - Redresser les UV, boucher les trous, chasser les n-gons.
  - [UV Straighten](#uv-tools) - Redresse les îles UV en un clic (bandes droites, courbes, en arc), range, trie, tourne, vérifie au damier et transfère les UV.
  - [NGon Fixer](#ngon-fixer) - Trouve les faces de 5 côtés et plus et les convertit en quads, en un clic.
  - [Grid Fill](#grid-fill) - Bouche un trou avec une grille de quads propre, aperçu en direct.
  - [Brick Wall](#brick-wall) - N'importe quel objet ou face -> mur de briques réaliste (appareils anglais, flamand...), usure, mortier, export des points pour Houdini.
  - [Model Check](#model-check) - Sanity check d'un modèle : 39 contrôles (scène, noms, transforms, topologie, UV). Un verdict, seulement les problèmes, Voir / Corriger sur chaque ligne.
- **Lighting** - Poser, disperser et régler les lights rapidement.
  - [Light Scatter](#light-scatter) - Disperse des lights Arnold sur des meshes (centre, surface, vertices) avec couleurs en température, dégradé ou palette.
  - [Fog Card](#fog-card) - 🧪 Des nappes de brume sur des planes (la fog card EasyFog d'Unreal) : une forme, déjà animée, éclairée par ta scène, avec le relief de sa normale.
  - [Fog 3D](#fog-volume) - 🧪 Ton fog procédural en VRAI volume (fluide texturé, sans simulation) : posé en un clic sur la sélection, éclairé par la scène, il bouge tout seul.
  - [Light Tools](#light-tools) - Exposure +/- en stops, sélection de toutes les lights, area light -> plane, light groups AOV.
  - [Render Layers](#render-passes) - 🧪 TES render layers dans un seul tableau coloré, lus tels que Maya les rend : une case = un clic (visible, matte, ombres seules, attrape-ombres, clay, absent).
- **Pipeline** - Sauver, exporter, organiser, checklists de livraison.
  - [Ingest (importer propre)](#ingest) - Importe n'importe quel asset (FBX, OBJ, ABC, USD, zip Sketchfab, dossier) et le rend propre : échelle, noms, historique, textures retrouvées, shaders Arnold.
  - [Save +1](#save-incremental) - Sauve la scène en version suivante : scene_v003.ma -> scene_v004.ma.
  - [Dossier de la scène](#open-scene-folder) - Ouvre le dossier de la scène courante dans l'explorateur.
  - [Checklists](#checklist) - Listes de choses à vérifier, cochables dans Maya, sauvées avec la scène.
  - [Export par Asset](#export-assets) - Exporte chaque asset de la scène dans son propre .ma, avec ses shaders.
  - [Asset propre](#export-clean) - 🧪 L'asset (ou le groupe) sélectionné exporté propre : posé en 0,0,0, pivot en bas, freeze, noms à la nomenclature, shaders et textures. Ta scène ne bouge pas.
  - [Thumb Cam](#thumb-cam) - Génère des vignettes carrées d'assets (caméra + lights auto, batch).
  - [Maya Clipboard](#maya-clipboard) - Copier-coller propre entre scènes Maya (sans pasted__ ni namespaces).
  - [Path Mapper](#path-mapper) - Remappe tous les chemins de la scène (textures, StandIns, caches, IES, références) avec une table De -> Vers.
  - [StandIn Tools](#standin-tools) - Exporte en .ass, remplace par des StandIns, met à jour les versions, boucle les séquences.
  - [Rapport de modifs](#scene-diff) - Ce qui a vraiment changé entre ta scène et une version d'avant : objets, déplacements, shaders, lumières, caméras, références, rendu. En clair, trié par importance.
  - [Enchaînements](#chains) - Enchaîne plusieurs outils en un clic (et un seul Ctrl+Z) : tes recettes, automatisées.
  - [Paramètres](#settings) - Adapte la toolbox à tes habitudes : nomenclature (_SH ou _MAT...), colorspaces, hiérarchie, sécurité, dossiers, export, interface. + passe de nettoyage des noms.
  - [Exemples](#examples) - Des scènes de démonstration et leur démarche : Render Passes (9 cas Arnold), Brick Wall (coins, faces, mur freezé), scène sale à réparer.
- **Labo 🧪** - Tes scripts à l'essai, et le banc d'essai de la toolbox (Crash Test).
  - [Labo](#labo) - Tes propres scripts (.py / .mel) à l'essai : liste, description, lancer, étagère, éditer.
  - [Crash Test](#crash-test) - Crée une scène neuve pleine de problèmes volontaires pour éprouver la toolbox.
- **Actions rapides** (barre du haut)
  - History - Supprime l'historique de construction de la sélection.
  - Freeze - Gèle translate / rotate / scale de la sélection.
  - Pivot centre - Pivot au centre de la bounding box.
  - Pivot bas - Pivot en bas au centre de la bounding box (props posés au sol).
  - Origine - Pivot en bas au centre, et l'asset posé au centre du monde (0, 0, 0).
  - Noms propres - Retire pasted__, décode FBXASC, renomme les shapes comme leur transform.
  - Isoler - Isole / désisole la sélection dans le viewport actif.
  - Snapshot - Copie de secours de la scène dans _snapshots/, sans changer de fichier.
  - Grouper - Ctrl+G en mieux : groupe nommé d'après la sélection (_grp), pivot en bas au centre.
  - Combiner - Combine en mieux : un seul mesh, nommé comme le PREMIER sélectionné, rangé à sa place, sans groupe ni transform vide, historique supprimé, pivot recentré.
  - Copier les noms - Copie les noms de la sélection dans le presse-papier (un par ligne).
  - Copier le chemin de la scène - Copie le chemin complet de la scène dans le presse-papier.
  - Copier ⇄ - Copie la sélection vers le presse-papier INTER-SCÈNES (aucune fenêtre).
  - Coller ⇄ - Colle le presse-papier inter-scènes : sans pasted__, sans namespace.
  - Rendre la sélection - Rendu de la seule région de l'image qui contient la sélection.
  - Même matériau - Sélectionne tout ce qui partage les shaders de la sélection.
  - Même taille - Sélectionne les objets de même taille (±5 %, même tournés).
  - Tout le caché - Sélectionne tout ce qui est caché (visibility off).
  - Assign+ - Assigne la sélection (shader / SG / textures + objets / faces), en forçant si Maya refuse.
  - Nouveau set - Mémorise la sélection dans un set (pastille dans la barre SETS).
  - Dossier des snapshots - Ouvre le dossier _snapshots de la scène courante.
- **Barre VUE** (bascules du viewport)
  - Textures - Affiche / cache les textures dans le viewport (touche 6).
  - Wire - Wireframe on shaded on / off.
  - X-Ray - Mode X-Ray (transparence) on / off.
  - Gris - Matériau par défaut (gris) on / off : juger les formes sans les shaders.
  - Géo seule - N'affiche que la géométrie (cache locators, curves, lights, caméras...).
  - Lumières - Éclairage du viewport par les lights de la scène (touche 7).
  - Polys - Affiche / cache le compteur de polygones (HUD).
  - Présentation - Vue propre en un clic : grille, HUD, manipulateurs, locators, lights, caméras, curves et ViewCube cachés. Re-clic = tout revient.
  - Cadrer - Cadre la sélection (ou toute la scène) dans TOUTES les vues.
- **Barre MAYA** : raccourcis vers les fenêtres de Maya

---

## Scène & Clean

_Diagnostiquer et nettoyer une scène, renommer proprement._

<a id="health"></a>

### <img src="../jerem_toolbox/resources/icons/health.png" width="22"> Santé

Est-ce que ma scène est propre ? Verdict en quelques secondes, Voir / Corriger sur chaque problème, puis Scene Doctor, Model Check ou Checklists pour aller plus loin.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Dès que la pastille en haut de la toolbox n'est pas verte ; avant de sauver une version, d'envoyer une scène ou de livrer.
- **Comment** :

  1. Clique la pastille Santé (en haut à droite de la toolbox) ou cette carte.  
  2. Le verdict et les problèmes s'affichent tout de suite, les erreurs en haut.  
  3. [Voir] sélectionne, [Corriger] répare (un Ctrl+Z), [→ outil] ouvre l'outil qui règle ça. [Corriger le sûr] fait tout le sûr d'un coup.  
  4. ALLER PLUS LOIN : Toute la scène (Scene Doctor), Le modèle (Model Check), Avant livraison (Checklists).  

> **À savoir** : La pastille se recalcule toute seule à l'ouverture, la sauvegarde et une nouvelle scène, sur 8 contrôles rapides seulement, avec un plafond d'une seconde : sur une scène lourde, ce qui n'a pas eu le temps est marqué « non vérifié » au lieu de geler Maya. Désactivable : Paramètres > Interface > Pastille Santé automatique. Tout reste sur ton poste.

<sub>Module `jerem_toolbox.tools.scene.health.show` · origine : Nouvel outil (feuille de route UX, phase 2) : réutilise les contrôles de Scene Doctor</sub>

<a id="scene-doctor"></a>

### <img src="../jerem_toolbox/resources/icons/scene_doctor.png" width="22"> Scene Doctor

Scanne la scène, liste les problèmes et les répare en un clic.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : À l'ouverture d'une scène reçue, après un import FBX/ABC, et TOUJOURS avant une livraison ou un envoi en rendu.
- **Comment** :

  1. La fenêtre analyse la scène à l'ouverture ([Analyser] pour relancer) : chaque contrôle affiche OK ou son nombre de problèmes (orange = à voir, rouge = à corriger).  
  2. Clique une ligne pour lire l'explication et la liste des objets, [Sélectionner] pour les retrouver dans Maya.  
  3. Coche ce que tu veux réparer puis [Réparer les cochés], ou [Tout réparer (sûr)] pour les corrections sans risque.  

> **À savoir** : Les contrôles 'rapport' (objets sans shader, scale négatif, objets cachés, textures manquantes...) ne modifient rien : ils te montrent où regarder. Option : limiter l'analyse à la sélection.

<sub>Module `jerem_toolbox.tools.scene.scene_doctor.show` · origine : scene_cleanup.py, bandeau 'Bye Bye les NODES / pasted__ / OPTI', remove_doubles.py, fix_shape_names.py, nettoyage du KB3D builder</sub>

<a id="renamer"></a>

### <img src="../jerem_toolbox/resources/icons/renamer.png" width="22"> Renamer

Renommer en lot avec aperçu : préfixe, suffixe, chercher/remplacer, numérotation, nettoyage des noms FBX.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Après un import (pasted__, FBXASC, Barrel1, Barrel2...), ou pour mettre un set aux conventions avant livraison.
- **Comment** :

  1. Sélectionne les objets (rien = toute la scène pour le nettoyage).  
  2. Remplis les champs : l'aperçu montre AVANT -> APRÈS en direct.  
  3. [Appliquer]. Un seul Ctrl+Z annule tout.  

> **À savoir** : Les noeuds référencés et les noeuds par défaut de Maya ne sont jamais touchés.

<sub>Module `jerem_toolbox.tools.scene.renamer.show` · origine : prefix_suffix.py, remove_doubles.py, fix_shape_names.py, nettoyage FBXASC du BMS builder</sub>

<a id="quick-sets"></a>

### <img src="../jerem_toolbox/resources/icons/quick_sets.png" width="22"> Quick Sets

Sélections mémorisées (objets ou faces) rappelées en un clic : barre SETS toujours visible.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Dès que tu resélectionnes souvent les mêmes choses : les vitres d'une façade, les faces d'un matériau, les props d'une zone, les lights d'une ambiance.
- **Comment** :

  1. Sélectionne (objets, groupes ou faces), clic sur [+] dans la barre SETS de la toolbox.  
  2. Clic sur une pastille = sélection ; Shift = ajouter ; Ctrl = retirer ; double-clic = renommer.  
  3. Alt+clic = la sélection REJOINT le set ; clic molette = supprime le set (Ctrl+Z le ramène).  
  4. Clic droit : retirer la sélection, couleur, isoler, cacher, supprimer. Clic droit sur [+] : prendre tes sets Maya existants.  
  Cette fenêtre : tous les sets en grand, avec un filtre.  

> **À savoir** : Ce sont de vrais sets Maya (Outliner), sauvés dans la scène. Supprimer un set ne supprime jamais son contenu. Raccourcis clavier : jerem_toolbox.run_set(1) sélectionne le 1er set.

<sub>Module `jerem_toolbox.tools.scene.quick_sets.show` · origine : Demande Jérémie (v0.12)</sub>

<a id="scene-setup"></a>

### <img src="../jerem_toolbox/resources/icons/scene_setup.png" width="22"> Scene Setup

Crée la hiérarchie de groupes standard (presets JSON éditables).

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Au tout début d'une scène, ou pour ranger une scène reçue en vrac.
- **Comment** :

  Choisis un preset (Shot VFX, ToDelete, Set Dress...) puis [Créer]. Les groupes déjà présents sont gardés. [Éditer les presets] ouvre le dossier des JSON pour créer les tiens.  

<sub>Module `jerem_toolbox.tools.scene.scene_setup.show` · origine : workflow/scene_setup.py + scene_setup.json, ToDeleteGrp (hello3)</sub>

---

## Set Dress

_Ranger, grouper, poser, disperser et aligner les assets._

<a id="setdress-organizer"></a>

### <img src="../jerem_toolbox/resources/icons/setdress_organizer.png" width="22"> SetDress Organizer

Range un set automatiquement : groupes vides, historique, noms, hiérarchie, meshes isolés, tri. Onglet Lighting pour les lights.

- **Niveau** : 🔴 Supprime / fusionne - fais un Save +1 avant
- **Quand l'utiliser** : Quand un set dress est fini mais en vrac dans l'outliner, avant de le livrer au lighting ou de le publier.
- **Comment** :

  1. Sélectionne le groupe du set (la 'cible', jamais renommée).  
  2. Onglet SetDress > [AUTO : Analyser, Renommer & Organiser].  
  3. Les actions manuelles permettent de regrouper par famille, renuméroter 01, 02... sans trous.  
  4. Onglet Lighting > [AUTO LIGHTING] renomme et trie les lights.  

> **À savoir** : Supprime les groupes vides et l'historique : sauvegarde avant. Coche 'Verrouiller la cible' pour travailler dans un groupe précis.

<sub>Module `jerem_toolbox.tools.setdress.setdress_organizer.show` · origine : SetDress & Lighting Toolbox v2.3 (hello3)</sub>

<a id="group-per-asset"></a>

### <img src="../jerem_toolbox/resources/icons/group_per_asset.png" width="22"> Group per Asset

Met chaque mesh dans son propre groupe <nom>_grp, le tout sous une racine.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Après l'import d'un kit FBX où tous les meshes arrivent à plat.
- **Comment** :

  Lance l'outil, donne le nom du groupe racine (mémorisé), valide. Relançable sans risque : ce qui est déjà rangé n'est pas touché.  

> **À savoir** : Ne touche jamais aux shaders ni aux assignations par face : DAG seulement.

<sub>Module `jerem_toolbox.tools.setdress.group_per_asset.show` · origine : maya_group_assets 1.0 (hello2)</sub>

<a id="transform-tools"></a>

### <img src="../jerem_toolbox/resources/icons/transform_tools.png" width="22"> Transform Tools

Pivots, freeze, lock, random T/R/S, offset, poser au sol / sur une surface, instances, sélection par nom ou par shader.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : En permanence pendant le set dress : c'est la boîte à gestes rapides.
- **Comment** :

  Chaque onglet = une famille de gestes. Sélectionne, clique. Les randoms ont une graine (seed) : même seed = même résultat.  

<sub>Module `jerem_toolbox.tools.setdress.transform_tools.show` · origine : pivots/*, lock/unlock, ungroup, scatter_randomize, batch_offset, match_transform, to_instances, select_by_meshname, select_by_shader, Snap to Surface (hello3)</sub>

<a id="asset-layout"></a>

### <img src="../jerem_toolbox/resources/icons/asset_layout.png" width="22"> Asset Layout

Aligne les assets en ligne pour les reviewer un par un, puis restaure.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Pour vérifier un kit (shaders, noms, échelle) asset par asset, ou préparer une planche de présentation.
- **Comment** :

  Sélectionne plusieurs groupes (ou UN groupe = ses enfants). [Aligner] les pose bord à bord. [<] [>] cadre l'asset précédent / suivant. [Restaurer] remet tout à sa place d'origine.  

<sub>Module `jerem_toolbox.tools.setdress.asset_layout.show` · origine : Maya Prep -> Asset Layout v1.0 (hello3)</sub>

<a id="color-tags"></a>

### <img src="../jerem_toolbox/resources/icons/color_tags.png" width="22"> Color Tags

Colore objets et groupes (viewport + outliner) pour s'y retrouver.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Pour repérer visuellement des familles d'assets, ce qui est à refaire, ce qui est validé.
- **Comment** :

  Sélectionne, clique une couleur de la palette. [Random] = une couleur par objet. [Reset] enlève les couleurs.  

<sub>Module `jerem_toolbox.tools.setdress.color_tags.show` · origine : Group Color (hello3)</sub>

---

## Shading

_Reconstruire les shaders Arnold, contrôler textures et colorspaces._

<a id="texture-builder"></a>

### <img src="../jerem_toolbox/resources/icons/texture_builder.png" width="22"> Arnold Texture Builder

Construit un aiStandardSurface par jeu de textures d'un dossier, avec colorspaces justes et correcteurs exposés.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Quand tu as un dossier de textures (Substance, kit acheté, Megascans...) et une scène avec des matériaux FBX à remplacer.
- **Comment** :

  1. Choisis le dossier de textures.  
  2. La fenêtre liste chaque matériau trouvé, avec ses maps et son état (couleur = verre, émissif, coulures...).  
  3. Choisis le colorspace des maps couleur (sRGB / ACEScg) et le mode (mettre à jour / recréer / ignorer).  
  4. [Construire] : basecolor -> aiColorCorrect, roughness/metal -> aiRange, normal -> aiNormalMap, verre et émissifs gérés.  

> **À savoir** : Les maps couleur sont en sRGB (ou ACEScg), tout le reste en Raw. Peut aussi générer les .tx (maketx de MtoA).

<sub>Module `jerem_toolbox.tools.shading.texture_builder.launch` · origine : KB3D -> Arnold Shader Builder v1.4 (hello2) ; remplace les 'Substance Painter -> Arnold' v1 à FINAL (hello1), mega2mat, connect_textures</sub>

<a id="breakup-edges"></a>

### <img src="../jerem_toolbox/resources/icons/breakup_edges.png" width="22"> Breakup Edges

Usure d'arêtes procédurale (courbure + bruit + bump + arêtes arrondies) ajoutée à un shader, qu'il existe déjà ou non.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Un asset trop propre : arêtes parfaites, sans éclats ni usure, sans repasser par Substance.
- **Comment** :

  1. Sélectionne des objets, des faces ou des shaders (Hypershade).  
  2. Choisis Léger / Moyen / Abîmé, ajuste les curseurs.  
  3. [AJOUTER LE BREAKUP]. Ensuite, sélectionner l'objet suffit : les curseurs règlent en direct.  
  [Retirer] remet la normale d'origine.  
  Pour baisser tout l'effet d'un coup : coche « Mix » et descends le curseur (0 = plus d'effet). Le preset du mesh sélectionné est surligné.  
  L'usure ne se voit PAS dans le viewport : [Voir en IPR]. [Voir le masque] : le mesh rend le masque en noir et blanc (blanc = usé), reclique pour revenir.  

> **À savoir** : 🧪 Arnold uniquement (aiCurvature, aiNoise, aiRoundCorners). Ta normal map ou ton bump déjà branché est gardé sous le breakup. Objet sans shader (lambert1) : un aiStandardSurface est créé et nommé selon la nomenclature (option dans ⋯). Un clic = un Ctrl+Z. Bruits en espace monde : la taille des éclats est en cm. Un glissé de curseur = un Ctrl+Z ; un curseur ne change que son réglage sur chaque shader sélectionné.

<sub>Module `jerem_toolbox.tools.shading.breakup_edges.show` · origine : Décortiqué du breakup_edges.ma de Jérémie (v0.25)</sub>

<a id="assign-by-name"></a>

### <img src="../jerem_toolbox/resources/icons/assign_by_name.png" width="22"> Smart Assign

Assigne les shaders tout seul : par nom de mesh (Facade_MAT -> Facade_MESH) ou un shader par tuile UDIM, avec les bons colorspaces.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Juste après l'Arnold Texture Builder, quand les assignations ont sauté après un import, ou quand chaque tuile UDIM d'un modèle doit avoir SON shader.
- **Comment** :

  Onglet « Par nom de mesh » :  
  1. [Analyser] : le tableau liste chaque shader et les meshes du même nom (<nom>, <nom>_MESH, _mesh, _GEO, _geo, _msh).  
  2. Vérifie la colonne État, puis [ASSIGNER].  
  Onglet « Par tuile UDIM » :  
  1. Choisis le dossier des textures (Nom_BaseColor.1001.png...) : les tuiles s'affichent.  
  2. Sélectionne le mesh, [ASSIGNER PAR TUILE] : un aiStandardSurface par tuile, assigné aux faces dont les UV tombent dans la tuile.  
  3. [Remettre les shaders d'avant]. Un seul Ctrl+Z dans tous les cas.  

> **À savoir** : Par nom : le nom de base du shader ignore namespace et suffixes _MAT, _SH, _SG, _mtl, _shader. UDIM : BaseColor / Emissive en sRGB, Roughness / Metal / Normal / Opacity en Raw (noms lus dans la config OCIO), normal via aiNormalMap. Une tuile utilisée par des faces mais sans texture est signalée et laissée telle quelle.

<sub>Module `jerem_toolbox.tools.shading.assign_by_name.show` · origine : Assignation par nom des builders 'Substance Painter -> Arnold' (hello.txt) ; mode UDIM = demande 'UDIM Texture Assigner' (upgrade, pas un outil de plus)</sub>

<a id="assign-plus"></a>

### <img src="../jerem_toolbox/resources/icons/assign_plus.png" width="22"> Assign+

LA porte pour mettre un shader : la sélection QUOI QU'IL ARRIVE (répare « Connection not made »), par nom / UDIM (Smart Assign), ou depuis ta Bibliothèque.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Chaque fois que tu assignes un shader à la main, et surtout quand Maya refuse (« Connection not made », mesh qui reste gris après un combine / duplicate / import).
- **Comment** :

  1. Hypershade : sélectionne le shader, le shading group ou juste les TEXTURES.  
  2. Viewport / Outliner : ajoute (Shift) les objets, groupes ou faces.  
  3. [ASSIGNER (FORCÉ)]. Textures seules = un aiStandardSurface créé et branché.  
  Sans fenêtre : Plus > Assign+ (ou un raccourci clavier : clic droit sur la carte).  
  Onglets : « Par nom / UDIM » = Smart Assign, « Bibliothèque » = Shader Library (la fenêtre se souvient du dernier onglet). Réglages et réparations : menu ⋯.  

> **À savoir** : Si Maya refuse : déverrouillage, coupure des connexions de shading fantômes / emmêlées (instObjGroups), passage par lambert1, puis la cible. Refuse proprement un SG de dôme / de light et un objet référencé (à corriger dans le fichier source). Un seul Ctrl+Z. Smart Assign et Shader Library utilisent le même moteur.

<sub>Module `jerem_toolbox.tools.shading.assign_plus.show` · origine : Demande Jérémie (v0.10) ; nectar de Connect_textures (entonnoir P2 « Brancher la sélection »)</sub>

<a id="material-unifier"></a>

### <img src="../jerem_toolbox/resources/icons/material_unifier.png" width="22"> Material Unifier

Nettoie les matériaux après un import FBX : noms canoniques, fusion des doublons (Wood1, Wood2... -> Wood), puis construction Arnold.

- **Niveau** : 🔴 Supprime / fusionne - fais un Save +1 avant
- **Quand l'utiliser** : Après un import FBX qui a dupliqué les matériaux (lambert12, Metal_panel3, FBXASC045...).
- **Comment** :

  1. Onglet NETTOYAGE : chaque ligne propose un nom propre (modifiable, [alt] fait défiler les autres candidats). Deux lignes au même nom seront fusionnées.  
  2. [Appliquer] : un matériau + un SG par nom, faces réassignées.  
  3. Onglet CONSTRUCTION (optionnel) : shaders Arnold depuis un dossier parent de textures (sous-dossiers UVmapping / Triplanar / Baked / Mask).  

> **À savoir** : Fusionne et supprime des matériaux : sauvegarde avant. Un seul Ctrl+Z pour tout le nettoyage.

<sub>Module `jerem_toolbox.tools.shading.material_unifier.main` · origine : BMS -> Maya Shader Builder v1.4 (hello2)</sub>

<a id="texture-manager"></a>

### <img src="../jerem_toolbox/resources/icons/texture_manager.png" width="22"> Texture & Colorspace Manager

Tableau de tous les file nodes : chemin, fichier manquant, colorspace, UDIM, filtre. Correction en lot + repath.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Avant un rendu, après un déplacement de textures, ou quand le rendu a des couleurs délavées / trop contrastées (mauvais colorspace).
- **Comment** :

  1. [Rafraîchir] : une ligne par texture (rouge = fichier introuvable, orange = colorspace suspect).  
  2. [Colorspace AUTO] : couleur -> sRGB/ACEScg, données -> Raw (d'après le nom du fichier).  
  3. Repath : remplace une partie du chemin sur la sélection.  
  4. Boutons UDIM / filtre / Alpha is Luminance sur les lignes cochées.  

<sub>Module `jerem_toolbox.tools.shading.texture_manager.show` · origine : colorspace_batch.py, colorspace_wish.py, setup_filenodes.py, set_udim.py, convert_paths.py</sub>

<a id="roughness-gamma"></a>

### <img src="../jerem_toolbox/resources/icons/roughness_gamma.png" width="22"> Roughness Gamma

Monte / baisse la roughness des shaders sélectionnés en un clic (gamma de l'aiColorCorrect).

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : En lookdev, quand tout est trop brillant ou trop mat.
- **Comment** :

  Sélectionne des meshes ou des groupes. Slider = gamma absolu, [x1.25] [/1.25] = relatif (garde les écarts entre shaders), [Reset 1.0].  

> **À savoir** : Gamma > 1 = plus rough. Ne crée ni ne supprime rien.

<sub>Module `jerem_toolbox.tools.shading.roughness_gamma.launch` · origine : Maya Prep -> Roughness Gamma v1.0 (hello3)</sub>

<a id="shader-preview"></a>

### <img src="../jerem_toolbox/resources/icons/shader_preview.png" width="22"> Shader Split Preview

Couleur aléatoire par shading group pour voir le découpage des matériaux, puis restauration exacte.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Pour vérifier qu'un asset a le bon découpage de matériaux avant de construire les shaders.
- **Comment** :

  Sélectionne l'asset (ou rien = toute la scène), lance. [Restaurer] remet les shaders d'origine.  

> **À savoir** : Ne touche ni aux noms ni aux assignations : branche juste un lambert temporaire.

<sub>Module `jerem_toolbox.tools.shading.shader_preview.launch` · origine : bms_random_sg_colors v1.0 (hello2)</sub>

<a id="wetness"></a>

### <img src="../jerem_toolbox/resources/icons/wetness.png" width="22"> Wetness (pluie & coulures)

Pluie automatique sur les shaders d'un asset : taches d'humidité façon marbre, flaques au sol, coulures depuis le haut des objets. 100 % noeuds natifs, réversible.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Plan de pluie, façades qui ont pris l'eau, coulures sous les corniches et fenêtres, sol mouillé après l'averse, look 'nuit humide'.
- **Comment** :

  1. Sélectionne l'asset (ou le set entier) et choisis d'où partent les coulures (haut de chaque élément sélectionné, ou de chaque mesh).  
  2. Optionnel : une texture de coulures (noir = mouillé) à la place du bruit.  
  3. [Mouiller la sélection] : chaque aiStandardSurface reçoit la couche mouillée (couleur assombrie, roughness d'eau, coat), pilotée par un masque commun.  
  4. Règle en direct : taches, flaques, coulures (longueur, densité, largeur, grain).  
  5. [Voir le masque] Final / Taches / Flaques / Coulures dans l'IPR, puis [Retour shaders]. [Sécher] remet tout exactement comme avant.  

> **À savoir** : Les coulures lisent la hauteur de chaque objet (attributs mtoa_constant_jtbTop / jtbHeight posés sur les shapes) : si tu déplaces un objet, clique [Coulures : recalculer les sommets]. Taches et flaques sont en espace monde, continues d'un asset à l'autre. Un shader qui utilise déjà le coat garde son coat.

<sub>Module `jerem_toolbox.tools.shading.wetness.show` · origine : Nouvel outil (demande Jérémie), aperçu du masque : dev/preview_wetness.py</sub>

<a id="grunge"></a>

### <img src="../jerem_toolbox/resources/icons/grunge.png" width="22"> Grunge (usure en 2 clics)

Rouille, saleté, poussière, mousse, coulures, arêtes usées : posées PAR-DESSUS les textures d'un asset en deux clics, réglables couche par couche, retirables.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Un asset texturé trop propre : métal qui a vécu, béton sale, bois abîmé.
- **Comment** :

  1. Sélectionne l'asset (objets, faces ou shaders aiStandardSurface).  
  2. Choisis une vignette : un matériau intelligent (plusieurs couches) ou une couche seule ; dosage Léger / Moyen / Abîmé.  
  3. [AJOUTER SUR LA SÉLECTION] (ou double-clic sur la vignette).  
  4. Dans « Couches du shader », choisis une couche : quantité, taille, douceur, portée, relief, couleur. [Voir le masque] montre où elle est dans l'IPR.  
  5. Optionnel : [Préparer l'asset] calcule une fois arêtes / haut / bas de chaque pièce (colorSet) : rendu plus rapide et plus juste sur un maillage dense.  

> **À savoir** : Rien n'est remplacé : chaque couche se mélange à la texture d'origine, la normal map reste dessous ; [Retirer] et ⋯ > Tout retirer remettent le shader exactement comme avant. Un seul shader, un seul BSDF (rapide). 7 couches au plus par shader. Un shader partagé par plusieurs objets les change tous (prévenu). Outil à côté de la toolbox (paquet jerem_grunge), 🧪 : à valider dans Maya.

<sub>Module `jerem_grunge.fenetre.show` · origine : Nouvel outil (demande Jérémie) inspiré du principe de Damage Control (add-on Blender) : techniques réécrites pour Arnold, aucun fichier ni valeur repris. Règles : docs/GRUNGE.md</sub>

<a id="shader-library"></a>

### <img src="../jerem_toolbox/resources/icons/shader_library.png" width="22"> Shader Library

Ta bibliothèque de shaders préférés : enregistrer, ranger par catégorie, importer (et assigner) en un clic, avec vignette et description.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Quand un shader est réussi : enregistre-le. Quand tu attaques un asset : pars d'un shader de la bibliothèque plutôt que de zéro.
- **Comment** :

  1. Enregistrer : sélectionne le shader (ou un objet qui le porte) > [Enregistrer la sélection...] > nom, catégorie, description, tags.  
  2. Importer : choisis dans la liste (recherche par nom / tag) > [Importer] ou [Importer + assigner à la sélection]. Double-clic = importer.  
  3. Textures introuvables : [Dossier de textures...] une fois, elles seront cherchées là.  

> **À savoir** : Chaque fichier est NETTOYÉ (enregistrement et import) : un shader importé ne peut jamais changer la résolution, l'OCIO ou les AOV de ta scène, ni réclamer des plugins d'autres studios. Colorspaces adaptés à la config de la scène. Dossier par défaut : shader_library/ du dépôt (modifiable).

<sub>Module `jerem_toolbox.tools.shading.shader_library.show` · origine : Nouvel outil (demande Jérémie) ; 5 shaders fournis (verres, métal packé, roche)</sub>

<a id="anti-tiling"></a>

### <img src="../jerem_toolbox/resources/icons/anti_tiling.png" width="22"> Anti-tiling & OSL

Casse la répétition des textures : rotation / décalage d'UV aléatoires par objet, en noeuds natifs. + bibliothèque de shaders OSL.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Sols, murs, dalles, planches, modules dupliqués qui montrent tous le même motif.
- **Comment** :

  1. Sélectionne les objets qui répètent la même texture.  
  2. Rotation oui / non (non pour les briques, planches orientées), amplitude du décalage, seed.  
  3. [Appliquer]. [Retirer] remet les textures comme avant.  
  Onglet OSL : choisis ton dossier de .osl, crée un aiOslShader, clique Compile.  

> **À savoir** : Toutes les maps d'un même objet reçoivent le même tirage (basecolor, roughness et normal restent alignées). Les textures dont l'alpha est utilisé sont ignorées. Équivalent natif de randomUVW (docs/OSL.md).

<sub>Module `jerem_toolbox.tools.shading.anti_tiling.show` · origine : Nouvel outil ; analyse des shaders OSL reçus (Arnold-OSL, oslShaders, scratched)</sub>

<a id="tx-converter"></a>

### <img src="../jerem_toolbox/resources/icons/tx_converter.png" width="22"> TX Converter

Convertit les textures d'un dossier en .tx Arnold (maketx), avec le bon colorspace et le nom attendu par Arnold.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Avant de lancer des rendus lourds : les .tx chargent plus vite et prennent moins de RAM.
- **Comment** :

  Choisis le dossier, vérifie la liste (colorspace lu depuis la scène), [Convertir]. Coche 'Use Existing .tx' pour qu'Arnold les prenne.  

> **À savoir** : Ne modifie pas les file nodes : Arnold charge le .tx tout seul.

<sub>Module `jerem_toolbox.tools.shading.tx_converter.launch` · origine : BMS TX Converter v1.0 (hello2)</sub>

---

## Modeling & UV

_Redresser les UV, boucher les trous, chasser les n-gons._

<a id="uv-tools"></a>

### <img src="../jerem_toolbox/resources/icons/uv_tools.png" width="22"> UV Straighten

Redresse les îles UV en un clic (bandes droites, courbes, en arc), range, trie, tourne, vérifie au damier et transfère les UV.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Bandes de corniches, trottoirs, câbles, ourlets, tuyaux qui arrivent tordus dans l'UV Editor ; avant de texturer ; pour vérifier l'étirement.
- **Comment** :

  1. Sélectionne un mesh (ou des faces / UV), choisis Horizontal ou Vertical.  
  2. [REDRESSER LES UV] : l'outil trouve le grand côté de chaque île et la redresse.  
  3. Une île particulière : sélectionne UNE rangée d'arêtes > [Redresser la rangée].  
  4. [Ranger (0-1)], [Aligner en ligne], [Tourner 90° / 180°].  
  5. Damier : 8 motifs, [Suivant] pour en changer, [Retirer] remet les shaders.  
  6. Transfert : objet pilote en premier, puis les cibles.  

> **À savoir** : Le redressement utilise Straighten Shell de Maya ; une île sans coins (disque, anneau fermé) est ignorée et comptée dans le message. Le damier mémorise les shaders d'origine (par face comprise) pour les remettre à l'identique.

<sub>Module `jerem_toolbox.tools.modeling.uv_tools.show` · origine : Nouvel outil (fonctions inspirées de 'Straight UVs Maya', code original)</sub>

<a id="ngon-fixer"></a>

### <img src="../jerem_toolbox/resources/icons/ngon_fixer.png" width="22"> NGon Fixer

Trouve les faces de 5 côtés et plus et les convertit en quads, en un clic.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Modèle importé (CAD, Sketchfab, booléens), avant un smooth, un export pour le jeu ou un rendu en subdivision ; quand Scene Doctor signale des n-gons.
- **Comment** :

  1. Sélectionne un ou plusieurs objets (ou un groupe).  
  2. [1. TROUVER LES N-GONS] les sélectionne : regarde-les.  
  3. [2. CONVERTIR EN QUADS]. Les compteurs disent ce qui a été fait.  
  Les quads du centre ne suivent pas le flux ? Ctrl+Z, coche « Tourner le motif », relance.  

> **À savoir** : Formes rondes (capuchons, couvercles) : sommet central posé sur la courbure + quads autour (nombre de côtés impair = 1 triangle). Formes creuses (L, T, U, étoile) : triangulées puis regroupées en quads. UV, shaders par face et arêtes dures sont gardés. Un seul Ctrl+Z.

<sub>Module `jerem_toolbox.tools.modeling.ngon_fixer.show` · origine : Nouvel outil (demande 'NGon Fixer'), code original</sub>

<a id="grid-fill"></a>

### <img src="../jerem_toolbox/resources/icons/grid_fill.png" width="22"> Grid Fill

Bouche un trou avec une grille de quads propre, aperçu en direct.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Trou laissé par une suppression de faces, bout de tuyau ou de cylindre à fermer, capuchon propre à la place d'un Fill Hole en n-gon.
- **Comment** :

  1. Mode Edge : sélectionne UNE arête du bord du trou.  
  2. [AUTO FILL] (ou Quad / Triangle) : le trou se remplit.  
  3. Règle Segments, Rotation, Offset, Relax : l'aperçu se met à jour.  
  4. [VALIDER (MERGE VERTEX)].  

> **À savoir** : Chaque réglage refait le remplissage en annulant SEULEMENT le précédent remplissage de l'outil : si tu as touché à la scène entre-temps, l'aperçu s'arrête au lieu d'annuler ton geste. Segments = anneaux de quads autour du centre.

<sub>Module `jerem_toolbox.tools.modeling.grid_fill.show` · origine : Nouvel outil (demande 'Grid Fill'), code original</sub>

<a id="brick-wall"></a>

### <img src="../jerem_toolbox/resources/icons/brick_wall.png" width="22"> Brick Wall

N'importe quel objet ou face -> mur de briques réaliste (appareils anglais, flamand...), usure, mortier, export des points pour Houdini.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Façades, murets, cheminées, pignons, sols pavés : dès qu'un blocking doit devenir de la vraie maçonnerie, ou pour préparer un mur à casser / détailler dans Houdini.
- **Comment** :

  1. Sélectionne des objets (boîte = mur plein, 2 parements si épais) ou des FACES (briques posées 4 mm devant la face, rangs taillés au contour : pignon, tour de fenêtre ; l'objet reste visible et sert de mortier).  
  2. Choisis la brique (FR, UK, US, romaine, pavé, parpaing ou sur mesure) et l'appareil.  
  3. Usure : un curseur pour tailles, angles et saillies irréguliers. Abîmées : briques marquées pour Houdini. [CONSTRUIRE LE MUR] (un Ctrl+Z, reconstruire remplace).  
  4. Mur sélectionné + [🎲 Nouveau tirage] : autre disposition, mêmes réglages.  
  5. Tes briques sculptées : sélectionne-les, [Mes briques sculptées = la sélection], puis construis (instances au hasard, retournées à 180°).  
  6. Houdini : [Exporter pour Houdini...] (.json) + [Copier le code Houdini] (Python SOP). Recette complète : docs/HOUDINI_BRIQUES.md.  

> **À savoir** : Un seul mesh de blocs (rapide), UV décalés par brique, color set « brickData » (R teinte, G variante, B abîmée) pour un aiUserDataColor. Un objet source est caché, jamais supprimée ; avec des faces, l'objet reste visible. Mur géant (> 150 000 briques) : confirmation avant de construire. Coins harpés tout seuls (un rang sur deux, un mur passe devant l'autre), même sur un pignon. Groupe sélectionné = chaque objet du groupe ; façade en plusieurs faces du même plan = un seul calepinage ; mur tourné puis freezé = orientation retrouvée.

<sub>Module `jerem_toolbox.tools.modeling.brick_wall.show` · origine : Nouvel outil (demande « mur de briques », idée de variantes retournées tirée d'un script partagé, code entièrement réécrit)</sub>

<a id="model-check"></a>

### <img src="../jerem_toolbox/resources/icons/model_check.png" width="22"> Model Check

Sanity check d'un modèle : 39 contrôles (scène, noms, transforms, topologie, UV). Un verdict, seulement les problèmes, Voir / Corriger sur chaque ligne.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Avant de livrer ou publier un asset, après un import, après une retopo ; quand un rendu, un smooth ou un export fait n'importe quoi sur un objet.
- **Comment** :

  1. Sélectionne l'asset (ou rien = toute la scène).  
  2. [VÉRIFIER]. Le verdict dit tout de suite si c'est propre.  
  3. Seuls les problèmes s'affichent, les erreurs en haut : [Voir] sélectionne les objets / faces / arêtes en cause, [Corriger] répare (un Ctrl+Z), [→ outil] ouvre l'outil qui règle ça.  
  4. [Corriger le sûr] : tout ce qui ne change rien de visible (nodes inconnus, shapes orphelines, noms de shapes, groupes vides), en un seul Ctrl+Z.  

> **À savoir** : Ne modifie rien tant que tu ne cliques pas sur Corriger. Profil « Sanity check complet » par défaut (tout sauf le chevauchement d'UV, lent) ; autres profils : Asset set dress, Livraison modeling, Temps réel, Essentiel. Menu ⋯ : régler les contrôles (cases, gravités), sauver ton profil (JSON), rapport JSON. Scene Doctor = santé de la SCÈNE ; Model Check = qualité du MODÈLE.

<sub>Module `jerem_toolbox.tools.modeling.model_check.show` · origine : modelChecker de Jakob Kousholt (MIT, docs/THIRD_PARTY.md) : liste de contrôles ; contrôles de scène inspirés du script « Check Asset » apporté par Jérémie (idées seulement, aucun code repris) ; moteur, profils, réparations et interface réécrits</sub>

---

## Lighting

_Poser, disperser et régler les lights rapidement._

<a id="light-scatter"></a>

### <img src="../jerem_toolbox/resources/icons/light_scatter.png" width="22"> Light Scatter

Disperse des lights Arnold sur des meshes (centre, surface, vertices) avec couleurs en température, dégradé ou palette.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Fenêtres de buildings, guirlandes, lampadaires, villes de nuit.
- **Comment** :

  Sélectionne les meshes, choisis le mode et la couleur, [Scatter]. La seed rend le résultat reproductible. [Supprimer le dernier scatter].  

<sub>Module `jerem_toolbox.tools.lighting.light_scatter.show` · origine : LightScatterTool (hello1)</sub>

<a id="fog-card"></a>

### <img src="../jerem_toolbox/resources/icons/fog_card.png" width="22"> Fog Card

🧪 Des nappes de brume sur des planes (la fog card EasyFog d'Unreal) : une forme, déjà animée, éclairée par ta scène, avec le relief de sa normale.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Brume au sol, nappes contre les rochers et au pied des arbres, fonds qui se perdent dans la brume : sans volume, sans temps de rendu d'un aiAtmosphereVolume partout.
- **Comment** :

  1. La première fois : « Textures » = ton dossier EasyFogMaya (celui qui contient textures/). Pas de pack ? [Créer des textures de secours].  
  2. Clique une forme, règle la largeur, [CRÉER UNE CARTE] : un plane à l'origine, face à +Z, déjà animé. Place-le dans le décor (le bas peut rentrer dans le sol : il s'efface au contact).  
  3. Avec des cartes sélectionnées : Couleur, Densité, Relief, Lumière de la scène (combien la nappe prend le ciel, le soleil, l'area light...), [Animation] (oui / non), Vitesse, Bruit (le bruit global dans la nappe), Direction (↑ → ↓ ← ou un angle : le sens où file le bruit). Un clic sur une forme change celle des cartes sélectionnées. Case « toutes les cartes de la scène » : règle tout d'un coup.  
  4. Cartes posées il y a longtemps : sélectionne-les, ou leur groupe, ou rien (= toute la scène), [ANIMER LES CARTES] : chacune reçoit une vitesse au hasard entre tes deux bornes et un décalage dans le temps, pour que rien ne bouge en même temps. Autre seed = autre tirage.  
  5. Des planes à toi qui ne sont pas des fog cards : sélectionne-les (ou leur groupe), [Convertir en fog cards] : ils gardent leur place, leur forme et leurs UV.  
  6. IPR Arnold : la nappe ondule, prend la lumière du ciel et du soleil.  

> **À savoir** : Tout le reste (fondus caméra / décor, vent, émission, flowmap...) vit dans la Channel Box > Extra Attributes de la carte : les maths de l'outil d'origine tournent derrière, intactes. Timeline qui rame avec des cartes d'avant : ⋯ > Timeline plus fluide (ANIMER le fait aussi). L'animation est une expression sur le temps : elle tourne aussi en rendu batch. Les textures EasyFog ne sont pas dans la toolbox (licence du pack) : en rendu sur une autre machine, le dossier doit y être accessible au même chemin.

<sub>Module `jerem_toolbox.tools.lighting.fog_card.show` · origine : Fog Card 1.7 de Jérémie (EasyFogMaya), fenêtre simplifiée</sub>

<a id="fog-volume"></a>

### <img src="../jerem_toolbox/resources/icons/fog_volume.png" width="22"> Fog 3D

🧪 Ton fog procédural en VRAI volume (fluide texturé, sans simulation) : posé en un clic sur la sélection, éclairé par la scène, il bouge tout seul.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Brume de vallée, forêt dans le brouillard, rayons de soleil entre les arbres : quand les cartes ne suffisent plus (la caméra traverse la brume, ou la brume doit prendre les ombres).
- **Comment** :

  1. Sélectionne le décor à couvrir (ou rien : 200 x 15 x 150 m à l'origine), [AJOUTER LE FOG].  
  2. IPR Arnold (un fluide se voit mal dans le viewport).  
  3. Avec le fog sélectionné : Couleur, Densité, Taille du bruit, Détail, Couverture, [Animation], Vitesse et Direction (le sens où glisse la brume, 0° = celui d'origine). ⋯ > Remettre les réglages d'origine.  
  4. Fogs déjà posés : sélectionne-les, ou leur groupe, ou rien (= toute la scène), [ANIMER LES FOGS] : vitesse au hasard entre tes deux bornes (1 = l'original), chacun décalé. Les brumes de la démo Labo « Brume 3D » sont prises aussi.  
  5. Ton fog_procedural.ma importé (un fluide à toi) : sélectionne-le, [Reprendre mes fluides] : ses clés deviennent l'animation de l'outil, à la même vitesse.  

> **À savoir** : Réglages d'origine repris exactement de fog_procedural.ma. Densité, Taille et Vitesse : 1 = l'original. L'animation est une expression (image 1001 = ta valeur d'origine) : elle tourne en batch. Plus rapide : Détail plus bas, ou Step Size plus grand (Attribute Editor > Arnold).

<sub>Module `jerem_toolbox.tools.lighting.fog_volume.show` · origine : fog_procedural.ma de Jérémie</sub>

<a id="light-tools"></a>

### <img src="../jerem_toolbox/resources/icons/light_tools.png" width="22"> Light Tools

Exposure +/- en stops, sélection de toutes les lights, area light -> plane, light groups AOV.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Pour équilibrer un lighting rapidement sans ouvrir chaque light.
- **Comment** :

  Sélectionne des lights (ou rien = toutes), clique +1 / -1 stop, etc.  

<sub>Module `jerem_toolbox.tools.lighting.light_tools.show` · origine : exposure_batch.py, aov_lightgroups.py, AreaLightToPlane (hello1)</sub>

<a id="render-passes"></a>

### <img src="../jerem_toolbox/resources/icons/render_passes.png" width="22"> Render Layers

🧪 TES render layers dans un seul tableau coloré, lus tels que Maya les rend : une case = un clic (visible, matte, ombres seules, attrape-ombres, clay, absent).

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Dès qu'un plan a plus d'un render layer : voir d'un coup d'œil ce que chaque objet devient dans chaque layer, et le changer sans déplier les collections de Render Setup.
- **Comment** :

  1. Ouvre l'outil : tes layers (quels que soient leurs noms) sont lus. Lignes = ta hiérarchie (déplie les groupes), colonnes = tes layers.  
  2. Clique une case : ● Visible > ◐ Matte > ◌ Ombres seules > ▢ Attrape-ombres > ◆ Clay > · Absent. Clic droit pour choisir ; plusieurs lignes sélectionnées = toutes changent ; touches 1 à 6.  
  3. Procédural : à droite, les RÈGLES du layer (clic sur son nom) : un motif -> un état (« *_bg_* -> Matte », « perso_grp et son contenu -> Visible », « toutes les lumières -> Absent »). [+ Ma sélection] devine le motif (rock_01, rock_02 -> rock_*). Les objets ajoutés plus tard qui correspondent suivent tout seuls.  
  4. [APPLIQUER] : écrit règles et cases ✎, relit et vérifie chaque case.  
  Clic sur un nom de layer = l'afficher dans Maya ; clic droit = rendu oui / non, supprimer, retirer les collections JTB_. [+ Layer] : un layer à ton nom (vide, tout visible, tout clay...).  

> **À savoir** : Expérimental (🧪). Lecture : chaque layer est affiché un instant et l'outil lit les valeurs que Maya applique vraiment (membres, visibility, primaryVisibility, castsShadows, aiMatte, shader), puis revient sur ton layer. Écriture : une collection à motif JTB_R.. par règle (dans l'ordre, la dernière gagne), puis une collection JTB_<état>__<objet> par case changée (les exceptions gagnent sur les règles), le tout APRÈS tes collections ; tes collections ne sont jamais modifiées. Limite : si TA collection met un shader (clay...), repasser l'objet en Visible ne retire pas ce shader : la vérification le signale. « + » dans une case = groupe mélangé (survol pour le détail) ; point orange = autre shader que dans le masterLayer. L'ancienne version reste dans ⋯.

<sub>Module `jerem_toolbox.tools.lighting.render_layers.show` · origine : Nouvel outil (demande « render layers plus simples, façon passes de Karma »)</sub>

---

## Pipeline

_Sauver, exporter, organiser, checklists de livraison._

<a id="ingest"></a>

### <img src="../jerem_toolbox/resources/icons/ingest.png" width="22"> Ingest (importer propre)

Importe n'importe quel asset (FBX, OBJ, ABC, USD, zip Sketchfab, dossier) et le rend propre : échelle, noms, historique, textures retrouvées, shaders Arnold.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : À CHAQUE asset qui vient d'ailleurs : Sketchfab, Blender, Kitbash, sites gratuits, autre logiciel. Remplace File > Import.
- **Comment** :

  1. Glisse le fichier (ou le zip, ou le dossier) dans la fenêtre.  
  2. Vérifie les étapes cochées et l'échelle (Auto détecte les sources en mètres).  
  3. [IMPORTER PROPRE]. L'asset arrive sous <Asset>_grp, posé à l'origine, avec des aiStandardSurface (couleur sRGB, données Raw).  
  4. Lis le rapport : textures retrouvées, matériaux convertis, ce qui manque.  
  5. Un seul Ctrl+Z annule tout l'ingest.  

> **À savoir** : Seuls les noeuds importés sont touchés (namespace temporaire). Packs glTF / Sketchfab gérés : metallicRoughness (G = rough, B = metal) et ORM. Les .glb / .gltf / .blend n'ont pas d'importeur natif dans Maya 2022 : passe par un FBX.

<sub>Module `jerem_toolbox.tools.pipeline.ingest.show` · origine : Nouvel outil (demande Jérémie) ; idées de sketchfab_grab.py et des builders</sub>

<a id="save-incremental"></a>

### <img src="../jerem_toolbox/resources/icons/save_incremental.png" width="22"> Save +1

Sauve la scène en version suivante : scene_v003.ma -> scene_v004.ma.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Avant toute opération lourde (nettoyage, fusion de matériaux) et régulièrement.
- **Comment** :

  Un clic. Reconnaît toutes les conventions, en gardant le nombre de chiffres : shot_v003, shot_V0012, shot.v01, v003_shot, shot_v003_lighting (la dernière « vNNN »), et sans v : shot_0001, shot.001. Sans numéro : _v001 est ajouté. Jamais d'écrasement : si la version suivante existe, il prend la première libre.  

<sub>Module `jerem_toolbox.tools.pipeline.workflow.save_incremental` · origine : workflow/save_incremental.py</sub>

<a id="open-scene-folder"></a>

### <img src="../jerem_toolbox/resources/icons/open_scene_folder.png" width="22"> Dossier de la scène

Ouvre le dossier de la scène courante dans l'explorateur.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Pour retrouver vite les fichiers à côté de la scène.
- **Comment** :

  Barre d'actions > Plus ▾ > Dossier de la scène (ou épingle-le).  

<sub>Module `jerem_toolbox.tools.pipeline.workflow.open_scene_folder` · origine : workflow/open_scene_folder.py</sub>

<a id="checklist"></a>

### <img src="../jerem_toolbox/resources/icons/checklist.png" width="22"> Checklists

Listes de choses à vérifier, cochables dans Maya, sauvées avec la scène.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Avant une livraison, un rendu, un publish : pour ne rien oublier. Aussi comme to-do list de la journée.
- **Comment** :

  1. Choisis un modèle (Livraison set dress, Avant rendu...) ou une liste vide.  
  2. Coche au fur et à mesure ; certains points ont un bouton [Vérifier] qui lance le contrôle automatique.  
  3. La liste est enregistrée dans la scène (et exportable en JSON).  

<sub>Module `jerem_toolbox.tools.pipeline.checklist.show` · origine : Nouvel outil</sub>

<a id="export-assets"></a>

### <img src="../jerem_toolbox/resources/icons/export_assets.png" width="22"> Export par Asset

Exporte chaque asset de la scène dans son propre .ma, avec ses shaders.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Pour transformer un kit importé en bibliothèque d'assets réutilisables.
- **Comment** :

  1. Sélectionne UN groupe (= ses enfants sont les assets) ou plusieurs assets, ou rien (= groupes de premier niveau).  
  2. Choisis le dossier de destination.  
  3. Coche les assets : vert = nouveau, jaune = à réexporter, bleu = à jour.  
  4. [Exporter]. Rapport CSV disponible.  

> **À savoir** : Les textures ne sont pas copiées : les .ma pointent vers les fichiers existants.

<sub>Module `jerem_toolbox.tools.pipeline.export_assets.show` · origine : Export par asset v1.1 (hello2)</sub>

<a id="export-clean"></a>

### <img src="../jerem_toolbox/resources/icons/export_clean.png" width="22"> Asset propre

🧪 L'asset (ou le groupe) sélectionné exporté propre : posé en 0,0,0, pivot en bas, freeze, noms à la nomenclature, shaders et textures. Ta scène ne bouge pas.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Pour récupérer un asset placé dans un décor et en faire un fichier propre de bibliothèque, sans défaire ton set dress.
- **Comment** :

  1. Sélectionne l'asset, ou plusieurs (un fichier chacun).  
  2. Choisis le dossier (« ... » ou ▾ pour les récents).  
  3. Recette : pivot en bas ou au centre, remettre droit, noms, textures copiées ou non.  
  4. [EXTRAIRE L'ASSET PROPRE]. La ligne du bas dit ce qui est écrit et confirme que l'original n'a pas bougé.  

> **À savoir** : 🧪 Tout se fait sur une COPIE, supprimée après l'export : ta scène garde ses positions, ses noms et ses chemins (les noms de shaders et chemins de textures ne changent que dans le fichier). Le fichier garde les unités et la taille de la scène. Les fichiers écrits ne s'annulent pas. Textures lues : nodes « file » (pas aiImage).

<sub>Module `jerem_toolbox.tools.pipeline.export_assets.show_clean` · origine : Nouvel outil (demande de Jérémie)</sub>

<a id="thumb-cam"></a>

### <img src="../jerem_toolbox/resources/icons/thumb_cam.png" width="22"> Thumb Cam

Génère des vignettes carrées d'assets (caméra + lights auto, batch).

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Pour illustrer une bibliothèque d'assets ou une planche de review.
- **Comment** :

  Sélectionne l'asset (ou un groupe pour le batch), règle résolution et marge, [Render] ou [Capture viewport].  

> **À savoir** : Crée une caméra et un rig de lights dédiés (groupes séparés).

<sub>Module `jerem_toolbox.tools.pipeline.thumb_cam.launch` · origine : THUMB CAM v1.4 + patchs v1.5 (hello3)</sub>

<a id="maya-clipboard"></a>

### <img src="../jerem_toolbox/resources/icons/maya_clipboard.png" width="22"> Maya Clipboard

Copier-coller propre entre scènes Maya (sans pasted__ ni namespaces).

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Pour passer des objets d'une scène à une autre, même entre deux Maya ouverts.
- **Comment** :

  Scène A : sélectionne, [Export]. Scène B : [Import].  

> **À savoir** : Le presse-papier est un .mb dans Documents/maya/jerem_toolbox/.

<sub>Module `jerem_toolbox.tools.pipeline.maya_clipboard.show_dialog` · origine : Maya Clipboard (LeDamsss)</sub>

<a id="path-mapper"></a>

### <img src="../jerem_toolbox/resources/icons/path_mapper.png" width="22"> Path Mapper

Remappe tous les chemins de la scène (textures, StandIns, caches, IES, références) avec une table De -> Vers.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Scène ouverte sur un autre poste ou un autre OS (Windows <-> Linux), disque ou serveur renommé, projet archivé : tout est rouge dans le Texture Manager.
- **Comment** :

  1. [✨ Deviner depuis un dossier...] : montre où sont VRAIMENT les fichiers, les règles se remplissent toutes seules (ou tape-les : De D:/projets/  ->  Vers /mnt/projets/).  
  2. Coche les familles (textures, StandIns...) et regarde l'aperçu : avant / après / trouvé.  
  3. [REMAPPER].  

> **À savoir** : Par défaut un chemin ne change que si le nouveau fichier existe. UDIM et séquences (<UDIM>, ####) reconnus. Table gardée dans tes préférences, import / export JSON. Un seul Ctrl+Z, sauf les références (rechargées, après confirmation).

<sub>Module `jerem_toolbox.tools.pipeline.path_mapper.show` · origine : Nectar de jj_convertFilePath (chemins studio en dur) rendu générique</sub>

<a id="standin-tools"></a>

### <img src="../jerem_toolbox/resources/icons/standin_tools.png" width="22"> StandIn Tools

Exporte en .ass, remplace par des StandIns, met à jour les versions, boucle les séquences.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Scènes lourdes (forêts, foules, villes) : alléger le viewport et le rendu ; livrer des assets en .ass ; mettre à jour des StandIns après une nouvelle version.
- **Comment** :

  Exporter : sélection, mode (par objet / par enfant / un fichier), dossier, [EXPORTER EN .ASS] ; coche « Remplacer par des StandIns » pour alléger la scène dans la foulée.  
  StandIns de la scène : version et dernière version sur le disque, [↑ TOUT METTRE À LA DERNIÈRE VERSION], nouvelle version d'une source, mode d'affichage.  
  Boucle : sélectionne les StandIns d'une séquence, longueur, [BOUCLER] (décalage aléatoire).  

> **À savoir** : Par défaut le .ass contient la géométrie et les shaders (pas de lights ni de caméra). « Recentrer à l'origine » : le StandIn reprend la position de l'objet. Les .ass écrits restent sur le disque ; Ctrl+Z annule ce qui change dans la scène.

<sub>Module `jerem_toolbox.tools.pipeline.standin_tools.show` · origine : ASS_increment 1.0.2 + nb_assExporter + nb_ass_loop (entonnoir v0.6)</sub>

<a id="scene-diff"></a>

### <img src="../jerem_toolbox/resources/icons/scene_diff.png" width="22"> Rapport de modifs

Ce qui a vraiment changé entre ta scène et une version d'avant : objets, déplacements, shaders, lumières, caméras, références, rendu. En clair, trié par importance.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Avant de livrer, en fin de journée, ou quand « quelque chose a changé » et tu ne sais pas quoi.
- **Comment** :

  1. Ouvre ta scène : la version d'avant est proposée d'office (shot_v012 -> shot_v011).  
  2. [COMPARER] : le fichier d'avant est lu par Maya en fond, ta scène n'est pas touchée.  
  3. Lis les familles ; « Seulement les majeures » cache les petits gestes. Double-clic = sélectionner l'objet. ⋯ : exporter en HTML (dossier _rapports) ou copier en texte.  

> **À savoir** : 🧪 Objets suivis par UUID : un objet renommé ou rangé ailleurs reste le même. Le contenu des références n'est pas comparé (seulement leur chemin). Choisir la version sauvée de la scène elle-même = voir tes modifs non sauvées. Aussi en étape d'Enchaînements (Fin de journée).

<sub>Module `jerem_toolbox.tools.pipeline.scene_diff.show` · origine : Demande Jérémie (v0.27) : « des rapports de modifs légers et lisibles »</sub>

<a id="chains"></a>

### <img src="../jerem_toolbox/resources/icons/chains.png" width="22"> Enchaînements

Enchaîne plusieurs outils en un clic (et un seul Ctrl+Z) : tes recettes, automatisées.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Dès que tu refais toujours la même suite de gestes : nettoyer un import, publier un asset, recevoir une scène, avant rendu, exporter le set dress.
- **Comment** :

  1. Choisis un enchaînement à gauche (★ = fourni) ou [+ Nouveau].  
  2. [+ Ajouter une étape] (par famille), glisse pour réordonner, double-clic = réglages.  
  3. Sélectionne ce sur quoi travailler, [▶ LANCER] : le journal montre chaque étape.  
  4. [Enregistrer], puis [Ajouter à l'étagère] pour le lancer sans fenêtre.  
  TES SCRIPTS : + Ajouter une étape > Mes scripts (dossier Documents/maya/jerem_toolbox/scripts), ou glisse un .py / .mel sur la fenêtre. [▶ Tester l'étape] la lance seule pour mettre au point. Modèles dans Mes scripts > Exemples et la recette « Exemple : enchaîner MES scripts ».  

> **À savoir** : Les étapes barrière (Model Check, Bloquer si...) arrêtent l'enchaînement s'il y a un problème ; la Pause te laisse regarder. Snapshot automatique avant une étape risquée (rouge). Pas de code libre dans un enchaînement : ceux d'un collègue s'importent sans risque (un script qu'ils lancent est signalé à l'import). Un script avec run(selection) : retourner False arrête l'enchaînement, une phrase va au journal. En script : jerem_toolbox.run_chain("nom").

<sub>Module `jerem_toolbox.tools.pipeline.chains.show` · origine : Demande Jérémie (v0.6) : « une page d'enchaînements type recette »</sub>

<a id="settings"></a>

### <img src="../jerem_toolbox/resources/icons/settings.png" width="22"> Paramètres

Adapte la toolbox à tes habitudes : nomenclature (_SH ou _MAT...), colorspaces, hiérarchie, sécurité, dossiers, export, interface. + passe de nettoyage des noms.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : À l'installation, en arrivant sur un projet / un studio qui a ses conventions, ou quand un outil ne nomme pas comme toi.
- **Comment** :

  1. Choisis une section à gauche (Nomenclature d'abord).  
  2. Nomenclature : un préréglage ou tes suffixes un par un (l'ancien suffixe devient une variante reconnue), les règles, les exemples se mettent à jour en direct.  
  3. [LANCER LA PASSE DE NETTOYAGE] : la liste des noms à corriger, tu coches, un Ctrl+Z.  
  Tout est enregistré tout de suite. Sauvegarde : export / import JSON de tous tes réglages.  

> **À savoir** : Les outils qui CRÉENT (Texture Builder, Ingest, Smart Assign, Material Unifier, Shader Library, StandIn Tools, Grouper), RENOMMENT (Renamer) et CONTRÔLENT (Scene Doctor, Model Check) suivent la nomenclature. Chaque réglage dit quels outils l'utilisent.

<sub>Module `jerem_toolbox.tools.pipeline.settings_page.show` · origine : Demande Jérémie (v0.8) : « une section paramètres pour adapter les trucs génériques »</sub>

<a id="examples"></a>

### <img src="../jerem_toolbox/resources/icons/examples.png" width="22"> Exemples

Des scènes de démonstration et leur démarche : Render Passes (9 cas Arnold), Brick Wall (coins, faces, mur freezé), scène sale à réparer.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Pour voir une façon de faire avant de l'appliquer à ta scène, ou montrer un outil à quelqu'un.
- **Comment** :

  1. Choisis une carte, lis « Démarche ».  
  2. [Ouvrir la scène] : la toolbox propose d'enregistrer ta scène avant, puis ouvre l'exemple et l'outil concerné.  
  3. Suis les étapes, puis refais pareil sur TA scène (rien n'est imposé à tes fichiers).  

> **À savoir** : Les scènes viennent du dossier exemple/ (à côté de jerem_toolbox/). S'il n'a pas été copié, la scène est construite dans Maya. Rien n'est écrit dans ton projet.

<sub>Module `jerem_toolbox.tools.pipeline.examples.show` · origine : Demande de Jérémie : « charger les exemples de workflow depuis le tool » (v0.21)</sub>

---

## Labo 🧪

_Tes scripts à l'essai, et le banc d'essai de la toolbox (Crash Test)._

<a id="labo"></a>

### <img src="../jerem_toolbox/resources/icons/labo.png" width="22"> Labo

Tes propres scripts (.py / .mel) à l'essai : liste, description, lancer, étagère, éditer.

- **Niveau** : 🟠 Modifie la scène - Ctrl+Z annule tout le clic
- **Quand l'utiliser** : Un script à tester, un vieux script utile de temps en temps, un script d'un collègue : sans attendre qu'il devienne un vrai outil de la toolbox.
- **Comment** :

  1. Dépose tes scripts dans le dossier Labo ([Ouvrir le dossier], ou glisse-les sur la fenêtre).  
  2. Choisis-en un : sa description (docstring ou commentaires de tête) s'affiche.  
  3. [LANCER] (ou double-clic). [Ajouter à l'étagère] pour un bouton 🧪.  
  [+ Nouveau script] crée un modèle prêt à remplir.  

> **À savoir** : 🧪 Les scripts du Labo ne sont pas vérifiés par la toolbox. Un clic = un Ctrl+Z pour ce que le script fait dans la scène, si ses commandes sont annulables. Ils restent dans TON dossier (Paramètres > Dossiers), jamais dans le dépôt public. Un script devenu indispensable passe par l'entonnoir et devient un vrai outil.

<sub>Module `jerem_toolbox.tools.labo.labo.show` · origine : Proposé pendant l'entonnoir (tension.osl, nb_camOverscan) ; demandé par Jérémie (v0.9)</sub>

<a id="crash-test"></a>

### <img src="../jerem_toolbox/resources/icons/crash_test.png" width="22"> Crash Test

Crée une scène neuve pleine de problèmes volontaires pour éprouver la toolbox.

- **Niveau** : 🟢 Sûr - ne détruit rien
- **Quand l'utiliser** : Après une mise à jour de la toolbox, ou pour apprendre les outils sans risque.
- **Comment** :

  1. [Crash Test] : confirme (tu peux sauver la scène en cours).  
  2. Suis docs/TESTS.md ou la checklist « Test de la toolbox ».  

> **À savoir** : Ferme la scène courante (après confirmation). Rien n'est écrit sur le disque.

<sub>Module `jerem_toolbox.tools.pipeline.crash_test.show` · origine : Nouvel outil (scénarios de test de la v0.5)</sub>

---

## Actions rapides

Boutons de la barre du haut : un clic, sur la sélection, un seul Ctrl+Z.

| Action | Ce que ça fait | Quand |
|---|---|---|
| **History** | Supprime l'historique de construction de la sélection. | Après modélisation / déformation, avant livraison. |
| **Freeze** | Gèle translate / rotate / scale de la sélection. | Assets à remettre à zéro avant export. |
| **Pivot centre** | Pivot au centre de la bounding box. | Avant de tourner / scaler un objet sur lui-même. |
| **Pivot bas** | Pivot en bas au centre de la bounding box (props posés au sol). | Props et modules d'archi avant de les disperser au sol. |
| **Origine** | Pivot en bas au centre, et l'asset posé au centre du monde (0, 0, 0). | Avant d'exporter, de publier ou de faire une vignette d'un asset : il repart de l'origine. |
| **Noms propres** | Retire pasted__, décode FBXASC, renomme les shapes comme leur transform. | Juste après un import ou un copier-coller. |
| **Isoler** | Isole / désisole la sélection dans le viewport actif. | Pour travailler sur un asset au milieu d'un gros set. |
| **Snapshot** | Copie de secours de la scène dans _snapshots/, sans changer de fichier. | Juste avant une opération risquée (nettoyage, fusion, gros renommage). Proposé automatiquement avant les outils 'SAUVEGARDE AVANT'. |
| **Grouper** | Ctrl+G en mieux : groupe nommé d'après la sélection (_grp), pivot en bas au centre. | À chaque fois que tu groupes des objets en set dress. |
| **Combiner** | Combine en mieux : un seul mesh, nommé comme le PREMIER sélectionné, rangé à sa place, sans groupe ni transform vide, historique supprimé, pivot recentré. | Quand tu fusionnes les morceaux d'un objet (canette + couvercle + languette) et que tu ne veux pas l'outliner pollué par les groupes et transforms vides du Combine de Maya. |
| **Copier les noms** | Copie les noms de la sélection dans le presse-papier (un par ligne). | Pour un mail, un ticket, une note de review, un script. |
| **Copier le chemin de la scène** | Copie le chemin complet de la scène dans le presse-papier. | Pour envoyer la scène à quelqu'un ou la noter dans un ticket. |
| **Copier ⇄** | Copie la sélection vers le presse-papier INTER-SCÈNES (aucune fenêtre). | Pour envoyer des objets vers une autre scène, ou un autre Maya ouvert. |
| **Coller ⇄** | Colle le presse-papier inter-scènes : sans pasted__, sans namespace. | Dans la scène qui reçoit, après un Copier ⇄. |
| **Rendre la sélection** | Rendu de la seule région de l'image qui contient la sélection. | Vérifier un shader, une texture, un détail sans rendre toute l'image. |
| **Même matériau** | Sélectionne tout ce qui partage les shaders de la sélection. | Modifier ou isoler tous les objets d'un même matériau. |
| **Même taille** | Sélectionne les objets de même taille (±5 %, même tournés). | Retrouver toutes les caisses, chaises, lampadaires du même modèle. |
| **Tout le caché** | Sélectionne tout ce qui est caché (visibility off). | Avant livraison : supprimer ou assumer les objets cachés. |
| **Assign+** | Assigne la sélection (shader / SG / textures + objets / faces), en forçant si Maya refuse. | Assigner à la main sans ouvrir l'Hypershade d'assignation ni rater sur un mesh cassé. |
| **Nouveau set** | Mémorise la sélection dans un set (pastille dans la barre SETS). | Sauver une sélection pour la rappeler en un clic. |
| **Dossier des snapshots** | Ouvre le dossier _snapshots de la scène courante. | Pour récupérer une version d'avant un nettoyage. |

## Barre VUE

Bascules du viewport actif (ou de toutes les vues si aucune n'a le focus).

| Bouton | Ce que ça fait | Quand |
|---|---|---|
| **Textures** | Affiche / cache les textures dans le viewport (touche 6). | Pour vérifier les shaders ou alléger l'affichage. |
| **Wire** | Wireframe on shaded on / off. | Pour voir la densité du maillage ou les arêtes en set dress. |
| **X-Ray** | Mode X-Ray (transparence) on / off. | Pour voir ce qui est caché derrière ou dans les objets. |
| **Gris** | Matériau par défaut (gris) on / off : juger les formes sans les shaders. | Pour lire la composition et les volumes d'un set. |
| **Géo seule** | N'affiche que la géométrie (cache locators, curves, lights, caméras...). | Pour une vue propre en review ou en capture. |
| **Lumières** | Éclairage du viewport par les lights de la scène (touche 7). | Pour un aperçu rapide du lighting dans le viewport. |
| **Polys** | Affiche / cache le compteur de polygones (HUD). | Pour surveiller le poids d'un asset ou d'un set. |
| **Présentation** | Vue propre en un clic : grille, HUD, manipulateurs, locators, lights, caméras, curves et ViewCube cachés. Re-clic = tout revient. | Review avec le sup, capture d'écran, partage d'écran, playblast propre. |
| **Cadrer** | Cadre la sélection (ou toute la scène) dans TOUTES les vues. | Quand tu as perdu un objet, ou après un import. |

## Barre MAYA

Ouvre directement les fenêtres de Maya les plus utilisées. Le bouton **Plus** donne accès aux autres.

| Bouton | Fenêtre |
|---|---|
| **Hypershade** | Hypershade : shaders et textures |
| **Outliner** | Outliner : hiérarchie de la scène |
| **Attr.** | Attribute Editor (Ctrl+A) |
| **Render** | Render Settings |
| **Layers** | Render Setup : render layers, collections, overrides |
| **Arnold RV** | Arnold RenderView (IPR) |
| **Réfs** | Reference Editor |
| **UV** | UV Editor |
| **Nodes** | Node Editor |
| **Script** | Script Editor |
| Plus > Light Editor | Light Editor (toutes les lights de la scène) |
| Plus > Namespace Editor | Namespaces : renommer, fusionner, supprimer |
| Plus > Plug-in Manager | Charger mtoa, fbxmaya, AbcImport... |
| Plus > Color Management | Préférences de Color Management (OCIO) |
| Plus > Préférences | Préférences de Maya |
| Plus > Hotkey Editor | Raccourcis clavier de Maya |

## Clic droit sur un outil

- **Ajouter à l'étagère JeremToolbox** : un bouton de shelf avec l'icône de l'outil.
- **Assigner un raccourci clavier** : ex. Ctrl+Alt+D. Le jeu de raccourcis de Maya n'est jamais modifié : un jeu « JeremToolbox_Hotkeys » (copie du défaut) est créé.
- **Copier la commande Python** : `jerem_toolbox.run("id")`, pour tes scripts.
