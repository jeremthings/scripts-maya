# Inventaire : d'où vient chaque outil

Tri fait le 30/11/2026 à partir de quatre sources :

- `hello.txt` (5 251 lignes), `hello2.txt` (10 364), `hello3.txt` (5 734) : des scripts
  collés les uns à la suite des autres, **26 scripts** une fois découpés ;
- `MyToolbox` v0.8.5 (zip / 7z) : l'ancienne toolbox, **78 boutons** et environ 15 500 lignes.

Règle du tri : **on garde ce qui est générique et sert le set dress, le nettoyage de
scène ou les shaders**. On fusionne les doublons et on prend toujours la version la
plus récente. Le reste est écarté, avec la raison.

Légende : ✅ intégré tel quel (auto-lancement retiré, chemins studio neutralisés) ·
🔀 fusionné dans un nouvel outil · ⏫ remplacé par une version plus récente · ❌ écarté

## 1. Scripts des fichiers texte

| # | Script (version) | Lignes | Décision | Devient |
|---|---|---|---|---|
| hello·1 | KB3D Material Builder (simple, PNG) | 260 | ⏫ | Arnold Texture Builder |
| hello·2 | Fusion par shader + shader `_SH` + `IMPORT_grp` | 211 | ❌ | Combine destructif (polyUnite) propre à un import. À ressortir si besoin. |
| hello·3 | Substance Painter -> Arnold v1 (assignation par nom de mesh) | 582 | ⏫ | Arnold Texture Builder |
| hello·4 | **Maya Clipboard** (LeDamsss) | 148 | ✅ | Maya Clipboard (chemin studio -> `Documents/maya/jerem_toolbox/clipboard`) |
| hello·5 | Substance -> Arnold (suppression ancien réseau, choix EXR/PNG) | 786 | ⏫ | Arnold Texture Builder |
| hello·6 | Substance -> Arnold « Production Rewrite » | 1 098 | ⏫ | Arnold Texture Builder |
| hello·7a | **AreaLightToPlane** | 68 | ✅ | Light Tools > « Area lights -> planes » |
| hello·7b | **LightScatterTool** | 646 | ✅ | Light Scatter |
| hello·8 | Substance -> Arnold « FINAL STABLE » | 651 | ⏫ | Arnold Texture Builder |
| hello·9 | Substance -> Arnold « FINAL STABLE token split » | 779 | ⏫ | Arnold Texture Builder (voir la limite plus bas) |
| hello2·1 | **KB3D -> Arnold Shader Builder v1.4** | 2 022 | ✅ | **Arnold Texture Builder** (titres neutres, préfixe KB3D désactivé) |
| hello2·2a | **Export par asset v1.1** | 943 | ✅ | Export par Asset (sélection prise en compte, racine KB3D retirée) |
| hello2·2b | **BMS -> Maya Shader Builder v1.4** | 3 225 | ✅ | **Material Unifier** |
| hello2·2c | **bms_random_sg_colors v1.0** | 508 | ✅ | Shader Split Preview |
| hello2·3 | **maya_group_assets 1.0** | 709 | ✅ | Group per Asset |
| hello2·4a | **BMS TX Converter v1.0** | 1 081 | ✅ | TX Converter |
| hello2·4b | THUMB CAM v1.4 (copie sans patch) | 1 391 | ⏫ | Thumb Cam (version de hello3) |
| hello2·4c | ImagePlane Alpha Gain HUD | 475 | ❌ | Caméra / matchmove : hors du périmètre set dress |
| hello3·1 | **Group Color** | 235 | ✅ | Color Tags |
| hello3·2 | Lanceur `fogcard` (EasyFogMaya) | 7 | ✅ | **Fog Card** (v0.29 : l'outil EasyFogMaya 1.7 fourni ensuite, fenêtre simplifiée ; textures du pack non versionnées) |
| hello3·3 | Maya Prep -> Arnold Shader Builder v1.2 | 1 046 | ❌ | Propre au pipeline Blender « Maya Prep » (manifest.json). Le cas général est couvert par Arnold Texture Builder. |
| hello3·4 | **Maya Prep -> Asset Layout v1.0** | 237 | ✅ | Asset Layout |
| hello3·5 | **Maya Prep -> Roughness Gamma v1.0** | 331 | ✅ | Roughness Gamma |
| hello3·6a | **THUMB CAM v1.4 + patchs v1.5** | 1 972 | ✅ | Thumb Cam (la question `__LIGHTING__` est posée à l'ouverture, plus à l'import) |
| hello3·6b | AUTO ARNOLD SHADERS | 342 | ⏫ | Arnold Texture Builder |
| hello3·7 | Snap to Surface (installeur de shelf) | 143 | 🔀 | Transform Tools > Poser > « Poser sur la surface » (réécrit en fonction) |
| hello3·8 | ToDeleteGrp | 32 | 🔀 | Scene Setup, preset « ToDelete » |
| hello3·9 | **SetDress & Lighting Toolbox v2.3** | 1 370 | ✅ | SetDress Organizer |

**Assignation par nom de mesh** : les builders Substance de `hello.txt` assignaient le
shader au mesh `<Matériau>_MESH`. Arnold Texture Builder remplace les matériaux FBX par
correspondance de nom. Depuis la v0.2.0, l'outil **Smart Assign** (ex Assign by Mesh Name) couvre le cas
« un mesh = un jeu de textures » (à lancer après le builder).

## 2. Ancienne toolbox MyToolbox v0.8.5 (78 boutons)

| Ancien onglet | Ancien outil | Décision | Devient / raison |
|---|---|---|---|
| Workflow | Scene Setup + `scene_setup.json` | ✅ | Scene Setup (plusieurs presets, presets perso) |
| | Save Incremental, Open Scene Folder, Isolate | 🔀 | Actions rapides (Save +1, Dossier, Isoler) |
| | Convert to Instances, Match Transform | 🔀 | Transform Tools |
| Cleanup | Scene Cleanup, bandeau « Bye Bye NODES / pasted__ / OPTI » | 🔀 | **Scene Doctor** |
| | Fix nom des Shapes, Supprimer suffixes `_1 .001` | 🔀 | Scene Doctor + Renamer |
| | Prefix/Suffix | 🔀 | Renamer |
| | LOCK/UNLOCK Transform, Ungroup | 🔀 | Transform Tools |
| | Lock/Unlock Attributs (UI) | ❌ | Le Channel Box natif le fait |
| | Maya Clipboard | ⏫ | Version de hello.txt |
| Pivots | Centre, Bas, Center World, Align Pivots | 🔀 | Actions rapides + Transform Tools |
| Scatter | Scatter Randomize, Random Scale, Random Move | 🔀 | Transform Tools > Random (avec seed) |
| | Batch Offset, Batch Copy Transform | 🔀 | Transform Tools |
| | Select by Mesh Name | 🔀 | Transform Tools > Sélection |
| | Random Windows, Cable Generator, Place Decals, Atlas Duplication, Village, Ruins, Gizmo to Sphere | ❌ | Générateurs spécifiques, pas des gestes génériques. Place Decals et Cables peuvent revenir à la demande. |
| Shaders | MEGASCANS -> Arnold, Connect Textures | ⏫ | Arnold Texture Builder |
| | Shader Assigner (règles regex, 1 100 lignes) | ❌ | Remplacé par Material Unifier + Texture Builder |
| | Select by Shader | 🔀 | Transform Tools > Sélection |
| | Setup File Nodes, Set UDIM | 🔀 | Texture & Colorspace Manager |
| | Nouveau AiStandardSurface, AiStandard -> SurfaceShader, Hypershade double-clic, Reconnect NS, Create Shader Library | ❌ | Natif Maya, cas trop rares, ou couvert par Export par Asset |
| | Material Manager 5 (Dennis Porter) | ❌ | Outil tiers : pas redistribuable dans un dépôt public |
| Textures | Batch ColorSpace, ColorSpace manuel, Convert File Paths | 🔀 | **Texture & Colorspace Manager** |
| | Bake Textures, Card Photoshop, Disp Comfy, Interior Comfy | ❌ | Spécifiques (ComfyUI, Photoshop, ferme) |
| UVs | UV Switcher, UV Set Cleaner, Transfer UV, UV Random, UV Toolkit | ❌ | Hors périmètre v1.0. Anti-tiling : voir docs/OSL.md (randomUVW). |
| Modeling | Extract Faces, Merge Shapes, Combine, Boolean, Split ABC | ❌ | Outils de modélisation natifs de Maya |
| | Transfer Transform | 🔀 | Transform Tools > Match transform |
| Lighting | Change Exposure, AOV Light Groups | 🔀 | Light Tools |
| | Light on Mesh, Point Light Anime, Température aléatoire | 🔀 | Light Scatter (mode centre, couleurs en température) |
| | Light Toolbox | ❌ | Recouvre Light Tools + l'onglet Lighting du SetDress Organizer |
| Camera | Export/Import/Transfer Camera, Rename Cam v1/v2, Shot LUT | ❌ | Hors périmètre (layout / matchmove) |
| References | Edit Reference, Reload refs | ❌ | Reference Editor natif ; le Scene Doctor signale les refs déchargées |
| Import/Export | Sketchfab, Extract Megascans, Export .ass, StandIn, Previz .ass, FBX<->ABC | ❌ | Spécifiques ou natifs |
| (dossiers) | Blender/, Houdini/, Substance/, Docs/ | ❌ | Dépôt centré sur Maya. Les originaux restent dans ton archive locale. |

## 3. Nouveaux outils (n'existaient pas)

| Outil | Pourquoi |
|---|---|
| **Scene Doctor** | Un seul endroit pour diagnostiquer et réparer : 24 contrôles, dont les virus Maya (script nodes) et les colorspaces suspects. |
| **Renamer** | Fusion de 3 anciens scripts, avec un aperçu AVANT -> APRÈS. |
| **Texture & Colorspace Manager** | Fusion de 5 anciens scripts : toutes les textures dans un tableau, colorspace AUTO, repath, retrouver les manquants. |
| **Transform Tools** | Une quinzaine de petits scripts réunis par onglets. |
| **Checklists** | Demande : « des listes de trucs à checker dans Maya ». |
| **Wetness (pluie)** | Demande : « rajouter une pluie / wetness automatiquement sur les shaders ». |
| **UV Straighten** (v0.5) | Demande : fonctions de « Straight UVs Maya », réécrites en code original pour Maya 2022. |
| **NGon Fixer** (v0.5) | Demande « NGon Fixer » ; le Scene Doctor signale aussi les n-gons et y renvoie. |
| **Grid Fill** (v0.5) | Demande « Grid Fill » ; partage ses briques de topologie avec NGon Fixer. |
| **Smart Assign UDIM** (v0.5) | Demande « UDIM Texture Assigner » : traité comme une **upgrade** d'Assign by Mesh Name (2e onglet), pas un outil de plus. |
| **Crash Test** (v0.5) | Scène de test pour éprouver la toolbox (docs/TESTS.md). |
| **Model Check** (v0.6) | Demande « un quality check de modélisation » : liste de contrôles de modelChecker (Jakob Kousholt, MIT), moteur réécrit, corrélé au Scene Doctor. |
| **Enchaînements** (v0.6) | Demande « une page d'enchaînements type recette » : les recettes de docs/RECETTES.md, lancées en un clic. |

## 4. Entonnoir final des scripts envoyés en vrac (v0.6)

Règle de tri : on garde le **nectar** (ce que la toolbox ne sait pas déjà faire), on le
greffe sur un outil existant quand c'est le même geste, on crée un outil seulement si c'est
un vrai nouveau besoin. Rien de ceci n'est codé tant que Jérémie n'a pas validé la liste.

| Prio | Script(s) | Nectar | Décision | Cible |
|---|---|---|---|---|
| ⭐ P1 | `jj_place_decals` (795 l.) | Poser des decals en cliquant sur la surface (outil de dessin dans le viewport), rotation / échelle aléatoires, banque de decals | **Nouvel outil** | Set dress : « Decal Painter » |
| ✅ v0.7 | `ASS_increment`, `nb_assExporter`, `nb_ass_loop` | Exporter des .ass par objet ou par enfant ; passer un StandIn à la version suivante ; boucler une séquence .ass | **Nouvel outil** (3 scripts -> 1) | Pipeline : « StandIn Tools » |
| ✅ v0.7 | `jj_convertFilePath` | Remapper des chemins Linux <-> Windows sur les textures | **Outil Path Mapper** (couvre aussi StandIns, caches, IES, références : plus qu'une greffe du Texture Manager, qui y renvoie par un bouton) | Pipeline : « Path Mapper » |
| P2 | `combine_shapes_into_one` | Combiner un import éclaté en UN mesh propre (sans historique, pivot, freeze, soudure optionnelle) | **Greffe** | Action rapide « Combiner » + étape d'Enchaînement |
| ✅ v0.10 | `Connect_textures` | Brancher les file nodes sélectionnés sur un aiStandardSurface d'après leur suffixe | **Greffe** (utilise la table de suffixes du Texture Manager) | Texture Builder : « Brancher la sélection » |
| P2 | `nb_colorspace` | Renommer les file nodes d'après leur fichier ; deviner donnée / couleur en lisant les pixels (image grise = donnée) | **Greffe** | Texture Manager (renommage) + Scene Doctor (indice pixels) |
| P2 | `nb_cleanup` | Fusionner TOUS les namespaces ; supprimer les objets cachés | **Greffe** | Scene Doctor : réparations « Namespaces » et « Objets cachés » (avec confirmation) |
| ✅ | `jj_convert_FBX_ABC` | Convertir un dossier de FBX | **Absorbé (v0.6)** | Ingest PAR LOT + Enchaînement « Exporter tout le set dress ». Reste : format .abc dans Export par Asset (P3) |
| 🧪 | `tension.osl` | Carte d'étirement / compression (tissus, plis) | **Labo** (dépend d'OSL dans Arnold) | ton dossier OSL (onglet Bibliothèque OSL d'Anti-tiling) |
| 🧪 | `nb_camOverscan` | Dupliquer une caméra avec overscan | **Labo** (besoin rare) | ton dossier Labo (v0.9 : catégorie Labo 🧪) |
| ❌ | `vertex_move` | Déplacer des sommets | Écarté : natif Maya / Transform Tools | - |
| ❌ | `jj_bottomPivot` | Pivot en bas | Écarté : action rapide « Pivot bas » | - |
| ❌ | `jj_unparent` | Sortir de la hiérarchie | Écarté : Transform Tools > Pivots / hiérarchie | - |

Liste validée par Jérémie (v0.7). Faits : Path Mapper, StandIn Tools. Suivants : Decal Painter
(le plus gros) -> les greffes P2 en une itération. `nb_cleanup` « objets cachés » : déjà en partie
couvert par l'action « Tout le caché » (v0.7).

## Bilan

| | Avant | Après |
|---|---|---|
| Outils / boutons | 78 + 26 scripts en vrac | **38 outils + 18 actions rapides + 9 bascules de vue** (v0.10.0) |
| Doublons de builder de shaders | 9 versions | 2 outils, aux rôles distincts (Texture Builder, Material Unifier) |
| Chemins studio en dur | 5+ | 0 |
| Doc par outil | description d'une ligne | fiche « quoi / quand / comment / à savoir » dans Maya et sur GitHub |
