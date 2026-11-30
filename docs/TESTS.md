# Scénarios de test rapides

Le but : **éprouver la toolbox en 20 à 30 minutes** et remonter ce qui casse.
Chaque scénario dit quoi faire, ce qu'on doit voir, et le piège à vérifier (le « crash »).

## Préparer

1. Glisse `INSTALL_DRAG_DROP.py` dans le viewport : deux boutons apparaissent sur l'étagère
   *JeremToolbox* (logo = toolbox, cube vert = Modeling & UV).
2. Pipeline > **Crash Test** : une scène neuve se crée avec 7 groupes de test.
3. Ouvre Pipeline > Checklists > « Test de la toolbox » pour cocher au fur et à mesure.

Pour chaque problème : note l'outil, ce que tu as fait, le message (Script Editor) et,
si possible, une capture. Un outil qui passe tous ses scénarios peut perdre son 🧪.

> Règle d'or pendant les tests : **après chaque action, Ctrl+Z**. Un clic doit s'annuler
> en un seul Ctrl+Z et remettre la scène exactement comme avant.

---

## 1. Installation et fenêtre principale (2 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 1.1 | Clique le logo sur l'étagère | La toolbox, version 0.5.0 en haut | Pas d'erreur dans le Script Editor |
| 1.2 | Clique le cube vert « JTB Modeling » | La toolbox ouverte directement sur **Modeling & UV** | Refais un glisser-déposer : les boutons ne se dupliquent pas |
| 1.3 | Tape `pivot` puis `colorspace` puis `udim` dans la recherche | Les bons outils filtrés | Recherche sans accent : `ecran`, `réglage` / `reglage` |
| 1.4 | Survole une carte, clique `?` | Aide + GIF animé | NGon Fixer et Grid Fill ont leur GIF |
| 1.5 | Clic droit sur une carte > Ajouter à l'étagère | Un bouton sur l'étagère JeremToolbox | Le bouton lance bien l'outil |
| 1.6 | Plus > **Exporter mes réglages (JSON)** puis **Importer** | Message « N réglage(s) exporté(s) / importé(s) » | Importer un JSON quelconque : refusé proprement |
| 1.7 | Barre VUE > **Présentation**, puis re-clic | Grille, HUD, manipulateurs cachés, puis tout revient | Les réglages d'origine reviennent à l'identique |
| 1.8 | Ferme la toolbox, Recharger, rouvre | Même catégorie qu'avant | Les fenêtres d'outils ouvertes se ferment au rechargement |

## 2. Scene Doctor (3 min) - groupe `TEST_SceneDoctor` + `TEST_Modeling`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 2.1 | Ouvre Scene Doctor | pasted__, FBXASC, doublons (Crate), shape mal nommée, historique, groupes vides, scale négatif, objet caché, UV set vide, sans UV, sans shader, namespace OLD_IMPORT, layer vide, script node `breed_gene_TEST`, **N-gons** (NGon_Cylinder, NGon_LShape) | Chaque ligne sélectionne les bons objets au clic |
| 2.2 | Ligne « Noms en double » : regarde l'aperçu | `Crate -> Crate_01`, `Crate_02` | L'aperçu = les vrais noms après réparation |
| 2.3 | **Tout réparer (sûr)** | Les lignes sûres disparaissent | Les groupes vides, l'historique, les doublons NE sont PAS touchés (non sûrs) |
| 2.4 | Ctrl+Z une fois | Tout revient | Le script node est bien revenu (et reste inoffensif) |
| 2.5 | Ligne « Colorspace suspect » (Facade_Roughness en sRGB) > Réparer | Passe en Raw | La BaseColor reste en sRGB |

## 3. Renamer (2 min) - groupe `TEST_Renamer`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 3.1 | Sélectionne le groupe, ouvre Renamer, préfixe `PRP_`, numérotation | L'aperçu avant / après | Rien n'est renommé avant le clic |
| 3.2 | Renomme **sans rien sélectionner** | Une confirmation « toute la scène » | Annuler ne touche à rien |
| 3.3 | Action rapide **Noms** sur `pasted__lamp` | `lamp` | Un seul Ctrl+Z |

## 4. Set dress (4 min) - groupe `TEST_SetDress`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 4.1 | Sélectionne les 4 `Prop_Floating` puis `Terrain` en dernier, Transform Tools > Poser > sur une surface | Les props touchent le terrain bosselé | Un prop sans terrain dessous ne part pas à l'infini |
| 4.2 | Sélectionne `Crate_copy_01`, Transform Tools > Sélection > Meshes identiques, puis Instances | Les copies identiques trouvées puis instanciées | `Crate_copy_DIFFERENT_SHADER` : vérifie qu'il garde son shader rouge |
| 4.2b | SetDress Organizer sur `TEST_SetDress` (AUTO) | Vides, noms et tri rangés | Le groupe cible n'est jamais renommé |
| 4.3 | Barre : **Grouper** sur 2 props | Groupe nommé d'après les objets, pivot en bas | Ctrl+Z |
| 4.4 | Barre : **Pivot bas**, **Freeze**, **History** | Immédiat | Sur un objet référencé : message clair, pas d'erreur |
| 4.5 | **Copier ⇄** 2 props, nouvelle scène, **Coller ⇄** | Les props reviennent, sans `pasted__` ni namespace | Leurs shaders suivent |

## 5. Modeling & UV (6 min) - groupes `TEST_UV` + `TEST_Modeling`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 5.1 | UV Straighten : sélectionne `UV_CurvedStrip`, UV Editor, **STRAIGHT UVs** (Horizontal) | L'arc devient une bande droite horizontale | Vertical : la bande se met debout ; un seul Ctrl+Z |
| 5.2 | Sélectionne une rangée d'arêtes de la bande > **Rectify Selected** | Seule cette île est redressée, sur cette rangée | Sélection vide : message, pas d'erreur |
| 5.3 | **Rotate 90 / 180**, **Arrange**, **Sort** | Rotation par île ; rangé dans 0-1 ; alignées en ligne | Sans plugin Unfold3D : Arrange passe par le layout de secours |
| 5.4 | Damier : Appliquer, Suivant x3, Répétition 8, Retirer | Le damier change, se répète, puis les shaders d'origine reviennent | `Building_A` (shader par face) retrouve exactement ses shaders |
| 5.5 | Transfert : sélectionne la bande (pilote) + un duplicata | Les UV copiés | Topologie différente : choisir « Monde » |
| 5.6 | NGon Fixer : `NGon_Cylinder` > **1. TROUVER** | 2 n-gons (les capuchons) sélectionnés, compteur 2 | Sélection d'un groupe = tous ses meshes |
| 5.7 | **2. CONVERTIR** | Capuchons en quads autour d'un centre, compteurs à jour | UV et shader conservés ; un seul Ctrl+Z |
| 5.8 | NGon Fixer sur `NGon_LShape` (forme creuse) | Triangulé puis regroupé en quads, triangles restants comptés | Aucune face retournée (normales) |
| 5.9 | Coche « Tourner le motif », Ctrl+Z, reconvertir | Les quads centraux tournés d'un cran | - |
| 5.10 | Grid Fill : `Hole_Sphere`, mode Edge, UNE arête du trou > **AUTO FILL** | Le trou rempli en quads | Arête qui n'est pas de bord : message clair |
| 5.11 | Change Segments, Offset, Relax, « Tourner » | L'aperçu se refait à chaque cran | Bouge un autre objet puis change un réglage : l'aperçu s'arrête et **ton déplacement n'est pas annulé** |
| 5.12 | **VALIDER**, puis Ctrl+Z | Bord fusionné ; Ctrl+Z annule le remplissage | `Hole_Pipe` (bout de tuyau) : Triangle puis Quad |
| 5.13 | Scene Doctor à nouveau | Plus de ligne N-gons | - |

## 6. Shading (6 min) - groupe `TEST_Shading`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 6.1 | Texture Manager | 2 textures introuvables, 1 colorspace suspect | Repath vers un dossier vide : rien de cassé |
| 6.2 | Texture Manager > **Suffixes...** : ajoute `alb` -> couleur, Enregistrer | La table est gardée à la réouverture | Défauts : la table d'origine revient |
| 6.3 | Smart Assign, onglet **Par nom** : crée un mesh `Facade_MESH` | Facade_MAT trouvé, « à assigner » | Assigner puis Ctrl+Z |
| 6.4 | Smart Assign, onglet **Par tuile UDIM** : dossier avec `X_BaseColor.1001.png`, `X_BaseColor.1002.png`, `X_Roughness.1001.png` ; un plan dont les UV couvrent 0-2 en U | 2 shaders `X_1001_MAT`, `X_1002_MAT`, faces réparties | Roughness en Raw, BaseColor en sRGB ; **Reset** remet le shader d'avant |
| 6.5 | Wetness sur `Building_A` : preset **Averse**, Mouiller | Façade mouillée + coulures (IPR) | Sécher la sélection = shaders d'origine exacts |
| 6.6 | Wetness : Sauver un preset « Test », fermer, rouvrir | « Test » dans la liste | Suppr. sur « Averse » (fourni) : refusé gentiment |
| 6.7 | Shader Library : enregistrer `Facade_MAT` avec vignette « Rendu Arnold » | Vignette de sphère | Sans `kick` trouvé : bascule sur la capture viewport |
| 6.8 | Shader Library : importer *Rock* | Shader importé, colorspaces adaptés | La résolution / l'OCIO de la scène ne changent PAS |
| 6.9 | Anti-tiling sur les 3 `Crate_copy` | Textures tournées / décalées différemment | Retirer remet tout |

## 7. Lighting (2 min) - groupe `TEST_Lighting`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 7.1 | Light Tools sur les 2 area lights : exposure +1 | Les deux changent | Ctrl+Z |
| 7.2 | Light Scatter sur `Terrain` | Lights dispersées sur la surface | Nombre 0 ou rien de sélectionné : message, pas d'erreur |

## 8. Pipeline (4 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 8.1 | **Save +1** sur une scène jamais sauvée | Message + fenêtre Save As | Puis `_v002`, `_v003` aux clics suivants |
| 8.2 | Ingest : un .zip Sketchfab (FBX + textures), coche « Vérifier les correspondances » | Le tableau matériau -> textures, modifiable | Change une ligne : la conversion suit ton choix |
| 8.3 | Ingest avec « Exporter l'asset en .ma + vignette » | Un .ma + .png dans le dossier choisi | Le .ma ne contient aucun `requires` étranger |
| 8.4 | Export par Asset sur 2 groupes | 2 fichiers | Nom de fichier = nom du groupe |
| 8.5 | Checklists : coche 3 lignes, ferme Maya, rouvre | Les coches sont gardées | Bouton « vérifier » des lignes liées au Scene Doctor |

---

## Après les tests

- Note les retours dans une issue GitHub ou envoie-les directement : ils deviennent la P1
  de l'itération suivante (`docs/AMELIORATIONS.md`).
- Un outil qui a passé ses scénarios dans Maya 2022 perd son 🧪 dans le journal.
